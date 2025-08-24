# scoring_minimal.py
# Minimal-Scoring aus: url, video_id, create_time, views, account_handle, followers
# Erweitert um: likes, comments, shares für Engagement-Scoring
# Keine externen Abhängigkeiten außer sqlite3 + statistics

from __future__ import annotations
import sqlite3
import statistics
import datetime
import math
from typing import Optional, Tuple, List, Dict

DDL = """
CREATE TABLE IF NOT EXISTS videos_min (
  video_id TEXT PRIMARY KEY,
  url TEXT,
  create_time TEXT,           -- ISO UTC
  views INTEGER,
  followers INTEGER,
  account_handle TEXT,
  likes INTEGER,              -- NEU: Likes für Engagement-Scoring
  comments INTEGER,           -- NEU: Comments für Engagement-Scoring
  shares INTEGER,             -- NEU: Shares für Engagement-Scoring
  pulled_at TEXT              -- ISO UTC (Zeitpunkt des Scrapes)
);
CREATE INDEX IF NOT EXISTS idx_videos_min_ct ON videos_min(create_time);
CREATE INDEX IF NOT EXISTS idx_videos_min_acc ON videos_min(account_handle);

-- Optionale, einfache Materialisierung von Referenzen/Stats (kann auch on-the-fly berechnet werden)
CREATE TABLE IF NOT EXISTS ref_scores_30d (
  class_key TEXT PRIMARY KEY,        -- z.B. "age=1-3h|fdec=6"
  median_score REAL,
  mad_score REAL,
  n INTEGER,
  updated_at TEXT
);
"""

def ensure_db(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.executescript(DDL)
    return conn

# --------- Helpers ---------
def parse_iso(s: str) -> Optional[datetime.datetime]:
    try:
        # Prüfe ob es ein Unix-Timestamp ist
        if s.isdigit():
            # Unix-Timestamp (Sekunden seit Epoch)
            return datetime.datetime.fromtimestamp(int(s), tz=datetime.timezone.utc)
        
        # ISO ohne Zeitzone -> als UTC interpretieren
        dt = datetime.datetime.fromisoformat(s.replace("Z",""))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.astimezone(datetime.timezone.utc)
    except Exception:
        return None

def hours_since(dt: datetime.datetime) -> float:
    now = datetime.datetime.now(datetime.timezone.utc)
    return max((now - dt).total_seconds()/3600.0, 0.001)

def age_bucket(hours: float) -> str:
    # Passe Grenzen bei Bedarf an
    edges = [0.5, 1, 3, 6, 24, 72]
    for e in edges:
        if hours <= e:
            return f"<= {e}h"
    return "> 72h"

def percentile_breaks(values: List[int], deciles: List[float]) -> List[int]:
    if not values:
        return [0 for _ in deciles]
    s = sorted(values)
    out = []
    for p in deciles:
        k = max(0, min(len(s)-1, int(round(p*(len(s)-1)))))
        out.append(s[k])
    return out

def follower_decile(conn: sqlite3.Connection, followers: Optional[int], lookback_days: int = 30) -> int:
    if followers is None:
        return 5
    cur = conn.cursor()
    cur.execute("""
        SELECT followers FROM videos_min
        WHERE followers IS NOT NULL
          AND create_time >= datetime('now','-%d days')
        """ % lookback_days)
    vals = [r[0] for r in cur.fetchall()]
    if len(vals) < 50:
        # Fallback: grob schätzen
        # einfache Skala; anpassen, wenn Daten wachsen
        if followers < 1_000: return 1
        if followers < 5_000: return 3
        if followers < 20_000: return 5
        if followers < 100_000: return 7
        return 9
    brks = percentile_breaks(vals, [i/10 for i in range(1,10)])  # 10%,20%,...
    d = 1
    for i, b in enumerate(brks, start=1):
        if followers > b:
            d = i+1
    return min(max(d,1),10)

def robust_location_scale(values: List[float]) -> Tuple[Optional[float], Optional[float], int]:
    vals = [v for v in values if v is not None and math.isfinite(v)]
    n = len(vals)
    if n == 0:
        return None, None, 0
    med = statistics.median(vals)
    mad = statistics.median([abs(v - med) for v in vals]) or 1e-9
    return med, mad, n

def robust_z(x: float, med: float, mad: float) -> float:
    return (x - med) / (1.4826 * (mad if mad else 1e-9))

# --------- Data I/O ---------
def upsert_min(conn: sqlite3.Connection, *, video_id: str, url: str, create_time: str,
               views: Optional[int], followers: Optional[int], account_handle: Optional[str],
               likes: Optional[int] = None, comments: Optional[int] = None, shares: Optional[int] = None,
               pulled_at: str) -> None:
    sql = """
    INSERT INTO videos_min(video_id,url,create_time,views,followers,account_handle,likes,comments,shares,pulled_at)
    VALUES (?,?,?,?,?,?,?,?,?,?)
    ON CONFLICT(video_id) DO UPDATE SET
      url=excluded.url,
      create_time=excluded.create_time,
      views=COALESCE(excluded.views, videos_min.views),
      followers=COALESCE(excluded.followers, videos_min.followers),
      account_handle=COALESCE(excluded.account_handle, videos_min.account_handle),
      likes=COALESCE(excluded.likes, videos_min.likes),
      comments=COALESCE(excluded.comments, videos_min.comments),
      shares=COALESCE(excluded.shares, videos_min.shares),
      pulled_at=excluded.pulled_at
    """
    conn.execute(sql, (video_id, url, create_time, views, followers, account_handle, likes, comments, shares, pulled_at))
    conn.commit()

# --------- Baselines aus DB ---------
def class_baseline_vph(conn: sqlite3.Connection, abucket: str, fdec: int,
                       lookback_fast_days: int = 7, lookback_slow_days: int = 30) -> Tuple[Optional[float], Optional[float], int]:
    def fetch(abucket: str, days: int) -> List[float]:
        cur = conn.cursor()
        cur.execute(f"""
            SELECT v.views, v.create_time, v.followers FROM videos_min v
            WHERE v.views IS NOT NULL
              AND v.followers IS NOT NULL
              AND v.create_time >= datetime('now','-{days} days')
        """)
        rows = cur.fetchall()
        vals = []
        for views, ct, foll in rows:
            dt = parse_iso(ct)
            if not dt: continue
            h = hours_since(dt)
            if age_bucket(h) != abucket: 
                continue
            if follower_decile(conn, foll, lookback_days=days) != fdec:
                continue
            # KORRIGIERT: Views per Hour Berechnung
            vph = views / max(h, 0.5)
            vals.append(vph)
        return vals

    fast = fetch(abucket, lookback_fast_days)
    slow = fetch(abucket, lookback_slow_days)
    med_f, mad_f, n_f = robust_location_scale(fast)
    med_s, mad_s, n_s = robust_location_scale(slow)
    # Kombiniere schnell/stabil, fallback wenn leer
    if med_f is None and med_s is None:
        return None, None, 0
    if med_f is None: 
        return med_s, mad_s, n_s
    if med_s is None:
        return med_f, mad_f, n_f
    med = 0.7*med_f + 0.3*med_s
    mad = 0.7*(mad_f or 0) + 0.3*(mad_s or 0)
    n = n_f + n_s
    return med, mad, n

def creator_baseline(conn: sqlite3.Connection, handle: Optional[str], fdec: int,
                     lookback_days: int = 30) -> Tuple[Optional[float], int]:
    if not handle:
        return None, 0
    cur = conn.cursor()
    cur.execute("""
        SELECT views, create_time FROM videos_min
        WHERE account_handle = ? AND views IS NOT NULL
          AND create_time >= datetime('now','-%d days')
        ORDER BY create_time DESC
    """ % lookback_days, (handle,))
    vphs = []
    for views, ct in cur.fetchall():
        dt = parse_iso(ct)
        if not dt: continue
        h = hours_since(dt)
        # KORRIGIERT: Views per Hour Berechnung
        vph = views / max(h, 0.5)
        vphs.append(vph)
    if len(vphs) == 0:
        return None, 0
    med_c = statistics.median(vphs)
    return med_c, len(vphs)

def fdec_median(conn: sqlite3.Connection, fdec: int, lookback_days: int = 30) -> Optional[float]:
    cur = conn.cursor()
    cur.execute("""
        SELECT views, create_time, followers FROM videos_min
        WHERE views IS NOT NULL AND followers IS NOT NULL
          AND create_time >= datetime('now','-%d days')
    """ % lookback_days)
    v = []
    for views, ct, foll in cur.fetchall():
        dt = parse_iso(ct)
        if not dt: continue
        h = hours_since(dt)
        if follower_decile(conn, foll, lookback_days=lookback_days) != fdec:
            continue
        # KORRIGIERT: Views per Hour Berechnung
        vph = views / max(h, 0.5)
        v.append(vph)
    if not v: 
        return None
    return statistics.median(v)

def engagement_score(views: int, likes: Optional[int], comments: Optional[int], shares: Optional[int]) -> float:
    """Berechnet Engagement-Score basierend auf Likes, Comments und Shares relativ zu Views"""
    if views <= 0:
        return 0.0
    
    # Standardwerte für fehlende Daten
    likes = likes or 0
    comments = comments or 0
    shares = shares or 0
    
    # Engagement Rate = (Likes + Comments + Shares) / Views
    engagement_rate = (likes + comments + shares) / views
    
    # Normalisiere auf eine 0-10 Skala (typische Engagement-Raten sind 0.01-0.1)
    # 0.1 = 10% Engagement = perfekter Score
    normalized_score = min(engagement_rate * 100, 10.0)
    
    return normalized_score

def engagement_baseline(conn: sqlite3.Connection, abucket: str, fdec: int,
                       lookback_days: int = 30) -> Tuple[Optional[float], Optional[float], int]:
    """Berechnet Baseline für Engagement-Scores in einer Klasse"""
    cur = conn.cursor()
    cur.execute(f"""
        SELECT v.views, v.likes, v.comments, v.shares, v.create_time, v.followers FROM videos_min v
        WHERE v.views IS NOT NULL AND v.views > 0
          AND v.likes IS NOT NULL AND v.comments IS NOT NULL AND v.shares IS NOT NULL
          AND v.followers IS NOT NULL
          AND v.create_time >= datetime('now','-{lookback_days} days')
    """)
    
    engagement_scores = []
    for views, likes, comments, shares, create_time, followers in cur.fetchall():
        dt = parse_iso(create_time)
        if not dt: continue
        h = hours_since(dt)
        if age_bucket(h) != abucket: 
            continue
        if follower_decile(conn, followers, lookback_days=lookback_days) != fdec:
            continue
        score = engagement_score(views, likes, comments, shares)
        engagement_scores.append(score)
    
    return robust_location_scale(engagement_scores)

# --------- Score-Berechnung ---------
def score_item(conn: sqlite3.Connection, *, create_time: str, views: Optional[int],
               followers: Optional[int], account_handle: Optional[str],
               likes: Optional[int] = None, comments: Optional[int] = None, shares: Optional[int] = None) -> Dict[str, float]:
    # 0) Basiseigenschaften
    dt = parse_iso(create_time) if create_time else None
    if (views is None) or (dt is None):
        return {"z_anr": 0.0, "z_cbr": 0.0, "s_raw": 0.0, "z_star": 0.0, "z_engagement": 0.0}
    h = hours_since(dt)
    # KORRIGIERT: Views per Hour Berechnung
    vph = views / max(h, 0.5)

    # 1) Klassen
    ab = age_bucket(h)
    fdec = follower_decile(conn, followers, lookback_days=30)

    # 2) Klassen-Referenz (7d/30d gemischt)
    med_ref, mad_ref, n_ref = class_baseline_vph(conn, ab, fdec)
    if med_ref is None or mad_ref is None or mad_ref == 0:
        # Fallback: globale Referenz 30d
        cur = conn.cursor()
        cur.execute("SELECT views, create_time FROM videos_min WHERE views IS NOT NULL AND create_time >= datetime('now','-30 days')")
        vals = []
        for v, ct in cur.fetchall():
            dt2 = parse_iso(ct)
            if not dt2: continue
            hh = hours_since(dt2)
            # KORRIGIERT: Views per Hour Berechnung
            vals.append(v / max(hh, 0.5))
        med_ref, mad_ref, _ = robust_location_scale(vals)
        if med_ref is None or mad_ref is None or mad_ref == 0:
            med_ref, mad_ref = 1.0, 1.0

    z_anr = robust_z(vph, med_ref, mad_ref)

    # 3) Creator-Baseline mit Shrinkage
    med_c, n_c = creator_baseline(conn, account_handle, fdec)
    med_f = fdec_median(conn, fdec) or med_ref
    if med_c is None:
        vph_hat = med_f
        rho = 0.0
    else:
        w = min(1.0, n_c / 10.0)
        vph_hat = w*med_c + (1.0 - w)*med_f
        rho = w  # simple reliability proxy

    # log-Ratio robust z innerhalb Klasse (approx. global robust z)
    # Für Robustheit: z_cbr auf Basis der selben mad_ref skaliert (vereinfachung)
    if vph_hat <= 0:
        z_cbr = 0.0
    else:
        lr = math.log(max(vph, 1.0) / max(vph_hat, 1.0))
        # Skaliere log-Ratio mit derselben Streuung (heuristisch)
        z_cbr = lr / max(1.4826*(mad_ref/ max(med_ref,1e-9)), 1e-6)
        z_cbr *= rho  # Modulation mit Zuverlässigkeit

    # 4) NEU: Engagement-Score
    engagement_raw = engagement_score(views, likes, comments, shares)
    med_eng, mad_eng, n_eng = engagement_baseline(conn, ab, fdec)
    if med_eng is None or mad_eng is None or mad_eng == 0:
        # Fallback: globale Engagement-Baseline
        cur = conn.cursor()
        cur.execute("""
            SELECT views, likes, comments, shares FROM videos_min 
            WHERE views IS NOT NULL AND views > 0
              AND likes IS NOT NULL AND comments IS NOT NULL AND shares IS NOT NULL
              AND create_time >= datetime('now','-30 days')
        """)
        eng_scores = []
        for v, l, c, s in cur.fetchall():
            eng_scores.append(engagement_score(v, l, c, s))
        med_eng, mad_eng, _ = robust_location_scale(eng_scores)
        if med_eng is None or mad_eng is None or mad_eng == 0:
            med_eng, mad_eng = 5.0, 2.0  # Standardwerte
    
    z_engagement = robust_z(engagement_raw, med_eng, mad_eng)

    # 5) Rohscore (erweitert um Engagement)
    s_raw = 0.5*z_anr + 0.3*z_cbr + 0.2*z_engagement

    # 6) 30d-Kalibrierung pro Klasse
    # Berechne Median/MAD der S_raw in der Klasse (30d). On-the-fly:
    cur = conn.cursor()
    cur.execute("""
        SELECT views, create_time, account_handle, followers, likes, comments, shares FROM videos_min
        WHERE views IS NOT NULL AND create_time >= datetime('now','-30 days')
    """)
    s_vals = []
    for v, ct, ah, foll, l, c, s in cur.fetchall():
        dt2 = parse_iso(ct)
        if not dt2: continue
        h2 = hours_since(dt2)
        if age_bucket(h2) != ab: 
            continue
        if follower_decile(conn, foll, lookback_days=30) != fdec:
            continue
        # KORRIGIERT: Views per Hour Berechnung
        vph2 = v / max(h2, 0.5)
        # z_anr2
        za2 = robust_z(vph2, med_ref, mad_ref)
        # z_cbr2 (vereinfachte Form wie oben, mit gleichem vph_hat-Schema)
        med_c2, n_c2 = creator_baseline(conn, ah, fdec)
        med_f2 = med_f
        if med_c2 is None:
            vph_hat2 = med_f2; rho2 = 0.0
        else:
            w2 = min(1.0, n_c2/10.0)
            vph_hat2 = w2*med_c2 + (1.0-w2)*med_f2
            rho2 = w2
        if vph_hat2 <= 0:
            zc2 = 0.0
        else:
            lr2 = math.log(max(vph2,1.0)/max(vph_hat2,1.0))
            zc2 = lr2 / max(1.4826*(mad_ref/ max(med_ref,1e-9)), 1e-6)
            zc2 *= rho2
        # z_engagement2
        eng2 = engagement_score(v, l, c, s)
        ze2 = robust_z(eng2, med_eng, mad_eng)
        s_vals.append(0.5*za2 + 0.3*zc2 + 0.2*ze2)

    med_s, mad_s, n_s = robust_location_scale(s_vals)
    if med_s is None or mad_s is None or mad_s == 0:
        z_star = s_raw  # Fallback: ungekalibriert
    else:
        z_star = (s_raw - med_s) / (1.4826*(mad_s or 1e-9))

    return {
        "z_anr": z_anr, 
        "z_cbr": z_cbr, 
        "z_engagement": z_engagement,
        "s_raw": s_raw, 
        "z_star": z_star,
        "engagement_raw": engagement_raw,
        "views_per_hour": vph,  # NEU: Füge Views per Hour hinzu
        "age_hours": h,         # NEU: Füge Alter in Stunden hinzu
        "age_bucket": ab,       # NEU: Füge Age Bucket hinzu
        "follower_decile": fdec # NEU: Füge Follower Decile hinzu
    }

def get_score_breakdown(video_data: Dict[str, any]) -> Dict[str, any]:
    """Erstellt eine detaillierte Aufschlüsselung der Score-Komponenten für Visualisierung"""
    return {
        "components": {
            "z_anr": video_data.get("z_anr", 0.0),
            "z_cbr": video_data.get("z_cbr", 0.0),
            "z_engagement": video_data.get("z_engagement", 0.0)
        },
        "weights": {
            "z_anr": 0.5,
            "z_cbr": 0.3,
            "z_engagement": 0.2
        },
        "raw_scores": {
            "s_raw": video_data.get("s_raw", 0.0),
            "z_star": video_data.get("z_star", 0.0),
            "engagement_raw": video_data.get("engagement_raw", 0.0)
        },
        "metadata": {
            "views_per_hour": video_data.get("views_per_hour", 0.0),
            "age_hours": video_data.get("age_hours", 0.0),
            "age_bucket": video_data.get("age_bucket", ""),
            "follower_decile": video_data.get("follower_decile", 5)
        }
    }

def calculate_views_per_hour(create_time: str, views: int, pulled_at: str = None) -> float:
    """
    Berechnet Views pro Stunde basierend auf Upload-Zeit und Abruf-Zeit
    
    Args:
        create_time: Upload-Zeit (ISO Format)
        views: Anzahl der Views
        pulled_at: Abruf-Zeit (ISO Format), falls None wird aktuelle Zeit verwendet
    
    Returns:
        Views pro Stunde als float
    """
    dt_upload = parse_iso(create_time)
    if not dt_upload or views is None or views <= 0:
        return 0.0
    
    if pulled_at:
        dt_pulled = parse_iso(pulled_at)
        if not dt_pulled:
            dt_pulled = datetime.datetime.now(datetime.timezone.utc)
    else:
        dt_pulled = datetime.datetime.now(datetime.timezone.utc)
    
    # Berechne Stunden zwischen Upload und Abruf
    hours_diff = max((dt_pulled - dt_upload).total_seconds() / 3600.0, 0.5)
    
    # Views pro Stunde
    vph = views / hours_diff
    
    return vph

def get_video_performance_metrics(create_time: str, views: int, likes: int = None, 
                                 comments: int = None, shares: int = None, 
                                 pulled_at: str = None) -> Dict[str, float]:
    """
    Berechnet umfassende Performance-Metriken für ein Video
    
    Returns:
        Dictionary mit verschiedenen Performance-Metriken
    """
    dt_upload = parse_iso(create_time)
    if not dt_upload or views is None or views <= 0:
        return {
            'views_per_hour': 0.0,
            'hours_since_upload': 0.0,
            'engagement_rate': 0.0,
            'like_rate': 0.0,
            'comment_rate': 0.0,
            'share_rate': 0.0
        }
    
    if pulled_at:
        dt_pulled = parse_iso(pulled_at)
        if not dt_pulled:
            dt_pulled = datetime.datetime.now(datetime.timezone.utc)
    else:
        dt_pulled = datetime.datetime.now(datetime.timezone.utc)
    
    # Stunden seit Upload
    hours_diff = max((dt_pulled - dt_upload).total_seconds() / 3600.0, 0.5)
    
    # Views pro Stunde
    views_per_hour = views / hours_diff
    
    # Engagement-Metriken
    likes = likes or 0
    comments = comments or 0
    shares = shares or 0
    
    engagement_rate = (likes + comments + shares) / views if views > 0 else 0.0
    like_rate = likes / views if views > 0 else 0.0
    comment_rate = comments / views if views > 0 else 0.0
    share_rate = shares / views if views > 0 else 0.0
    
    return {
        'views_per_hour': views_per_hour,
        'hours_since_upload': hours_diff,
        'engagement_rate': engagement_rate,
        'like_rate': like_rate,
        'comment_rate': comment_rate,
        'share_rate': share_rate
    }

# --------- Test-Funktionen ---------
def test_scoring():
    """Testet das Scoring-System mit Beispieldaten"""
    import tempfile
    import os
    
    # Erstelle temporäre Datenbank
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tmp:
        db_path = tmp.name
    
    try:
        conn = ensure_db(db_path)
        
        # Füge Test-Daten hinzu
        now = datetime.datetime.now(datetime.timezone.utc)
        
        # Test-Video 1: Sehr erfolgreich
        test_data1 = {
            "video_id": "test1",
            "url": "https://tiktok.com/@test/video/1",
            "create_time": (now - datetime.timedelta(hours=2)).isoformat(),
            "views": 100000,
            "followers": 50000,
            "account_handle": "test_creator",
            "likes": 5000,
            "comments": 500,
            "shares": 200,
            "pulled_at": now.isoformat()
        }
        
        # Test-Video 2: Durchschnittlich
        test_data2 = {
            "video_id": "test2",
            "url": "https://tiktok.com/@test/video/2",
            "create_time": (now - datetime.timedelta(hours=6)).isoformat(),
            "views": 10000,
            "followers": 10000,
            "account_handle": "test_creator2",
            "likes": 500,
            "comments": 50,
            "shares": 20,
            "pulled_at": now.isoformat()
        }
        
        # Füge Daten hinzu
        upsert_min(conn, **test_data1)
        upsert_min(conn, **test_data2)
        
        # Teste Scoring
        score1 = score_item(conn, **{k: v for k, v in test_data1.items() 
                                   if k in ['create_time', 'views', 'followers', 'account_handle', 'likes', 'comments', 'shares']})
        
        print("Test Scoring Results:")
        print(f"Video 1 Score: {score1}")
        print(f"Views per Hour: {score1.get('views_per_hour', 0):.2f}")
        print(f"Age Hours: {score1.get('age_hours', 0):.2f}")
        print(f"Age Bucket: {score1.get('age_bucket', '')}")
        print(f"Follower Decile: {score1.get('follower_decile', 0)}")
        
        return score1
        
    finally:
        # Cleanup
        if os.path.exists(db_path):
            os.unlink(db_path)

if __name__ == "__main__":
    test_scoring()
