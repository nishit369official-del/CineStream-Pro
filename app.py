# CineStream Pro Studio v7 - Part 1/6
# (Database Initialization, Dynamic Shortener API & Core Helpers)

import os, urllib.request, urllib.parse, json, sqlite3, base64
from datetime import datetime
from flask import Flask, render_template_string, request, redirect, url_for, session, jsonify
from jinja2 import DictLoader

app = Flask(__name__)
app.secret_key = "cinestream_enterprise_pro_key_2026"

TMDB_API_KEY = "a7caad0119e422a02471cec54183a2f9"

def init_db():
    conn = sqlite3.connect('cineverse.db')
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL, category TEXT NOT NULL,
            poster TEXT NOT NULL, details TEXT NOT NULL,
            watch_link TEXT, download_link TEXT,
            seo_title TEXT, seo_desc TEXT, seo_keywords TEXT,
            banner_img TEXT, tmdb_id TEXT, imdb_rating TEXT, release_year TEXT,
            views INTEGER DEFAULT 0, clicks INTEGER DEFAULT 0
        )
    """)
    
    cursor.execute("PRAGMA table_info(posts)")
    cols = [c[1] for c in cursor.fetchall()]
    new_post_cols = [
        ('banner_img', "TEXT DEFAULT ''"),
        ('tmdb_id', "TEXT DEFAULT ''"),
        ('imdb_rating', "TEXT DEFAULT 'N/A'"),
        ('release_year', "TEXT DEFAULT ''")
    ]
    for c_name, c_type in new_post_cols:
        if c_name not in cols:
            cursor.execute(f"ALTER TABLE posts ADD COLUMN {c_name} {c_type}")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS episodes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL, episode_num INTEGER,
            title TEXT NOT NULL, watch_link TEXT, download_link TEXT,
            FOREIGN KEY(post_id) REFERENCES posts(id) ON DELETE CASCADE
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS traffic_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip_address TEXT, user_agent TEXT, referer TEXT,
            search_query TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            id INTEGER PRIMARY KEY, tg_link TEXT, tg_bot_token TEXT, tg_channel_id TEXT,
            tmdb_key TEXT, announcement TEXT, ad_script TEXT, popunder_script TEXT,
            direct_ad_link TEXT, global_download_link TEXT,
            shortener_api_url TEXT, shortener_api_key TEXT, shortener_enabled INTEGER DEFAULT 0,
            adblock_detector_enabled INTEGER DEFAULT 1,
            link_gateway_enabled INTEGER DEFAULT 1, gateway_timer_sec INTEGER DEFAULT 5,
            fake_player_ad_enabled INTEGER DEFAULT 1, auto_tg_post_enabled INTEGER DEFAULT 1,
            dmca_shield_enabled INTEGER DEFAULT 1
        )
    """)
    
    cursor.execute("PRAGMA table_info(settings)")
    s_cols = [c[1] for c in cursor.fetchall()]
    new_cols = [
        ('tg_bot_token', "TEXT DEFAULT ''"),
        ('tg_channel_id', "TEXT DEFAULT ''"),
        ('global_download_link', "TEXT DEFAULT ''"),
        ('shortener_api_url', "TEXT DEFAULT 'https://gplinks.in/api'"),
        ('shortener_api_key', "TEXT DEFAULT ''"),
        ('shortener_enabled', "INTEGER DEFAULT 0"),
        ('auto_tg_post_enabled', "INTEGER DEFAULT 1"),
        ('dmca_shield_enabled', "INTEGER DEFAULT 1")
    ]
    for c_name, c_type in new_cols:
        if c_name not in s_cols:
            cursor.execute(f"ALTER TABLE settings ADD COLUMN {c_name} {c_type}")

    cursor.execute("SELECT COUNT(*) FROM settings")
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
            INSERT INTO settings (id, tg_link, tg_bot_token, tg_channel_id, tmdb_key, announcement, ad_script, popunder_script, direct_ad_link, global_download_link, shortener_api_url, shortener_api_key, shortener_enabled, adblock_detector_enabled, link_gateway_enabled, gateway_timer_sec, fake_player_ad_enabled, auto_tg_post_enabled, dmca_shield_enabled)
            VALUES (1, 'https://t.me/yourchannel', '', '', '', '🚀 Welcome to CineStream Pro! High-Speed 4K/HD Streaming.', '', '', '', '', 'https://gplinks.in/api', '', 0, 1, 1, 5, 1, 1, 1)
        """)
    conn.commit()
    conn.close()

init_db()

def shorten_destination_url(destination_url):
    if not destination_url or destination_url in ['#', '']:
        return '#'
    s = get_settings_dict()
    if not s.get('shortener_enabled') or not s.get('shortener_api_key'):
        return destination_url
    try:
        api_base = s.get('shortener_api_url', 'https://gplinks.in/api').rstrip('/')
        api_key = s.get('shortener_api_key')
        encoded_dest = urllib.parse.quote(destination_url)
        req_url = f"{api_base}?api={api_key}&url={encoded_dest}"
        req = urllib.request.Request(req_url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=5) as response:
            res_data = json.loads(response.read().decode('utf-8'))
            if res_data.get('status') == 'success' and 'shortenedUrl' in res_data:
                return res_data['shortenedUrl']
            elif 'shorturl' in res_data:
                return res_data['shorturl']
    except Exception: pass
    return destination_url

def encode_safe_link(url_str):
    if not url_str or url_str == '#': return '#'
    return base64.b64encode(url_str.encode('utf-8')).decode('utf-8')

def decode_safe_link(encoded_str):
    if not encoded_str or encoded_str == '#': return '#'
    try:
        return base64.b64decode(encoded_str.encode('utf-8')).decode('utf-8')
    except Exception:
        return encoded_str

def get_settings_dict():
    conn = sqlite3.connect('cineverse.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM settings WHERE id = 1")
    row = cursor.fetchone()
    cursor.execute("PRAGMA table_info(settings)")
    cols = [c[1] for c in cursor.fetchall()]
    conn.close()
    return dict(zip(cols, row)) if row else {}

def row_to_post(row):
    if not row: return None
    def safe_int(v):
        try: return int(v)
        except: return 0
    return {
        'id': row[0], 'title': row[1], 'category': row[2], 'poster': row[3],
        'details': row[4], 'watch_link': row[5] or '#', 'download_link': row[6] or '#',
        'seo_title': row[7] or row[1], 'seo_desc': row[8] or '', 'seo_keywords': row[9] or '',
        'banner_img': row[10] if len(row)>10 else '',
        'tmdb_id': row[11] if len(row)>11 else '',
        'imdb_rating': row[12] if len(row)>12 else 'N/A',
        'release_year': row[13] if len(row)>13 else '',
        'views': safe_int(row[14]) if len(row)>14 else 0, 
        'clicks': safe_int(row[15]) if len(row)>15 else 0
    }

def log_visitor_traffic(req, search_q=""):
    try:
        ip = req.remote_addr or "127.0.0.1"
        agent = req.headers.get('User-Agent', 'Unknown')
        referer = req.headers.get('Referer', 'Direct Search')
        conn = sqlite3.connect('cineverse.db')
        cursor = conn.cursor()
        cursor.execute("INSERT INTO traffic_logs (ip_address, user_agent, referer, search_query) VALUES (?, ?, ?, ?)", (ip, agent, referer, search_q))
        conn.commit()
        conn.close()
    except Exception: pass
# CineStream Pro Studio v7 - Part 2/6
# (Story-Telling HTML Formatting, TMDb & Base Template with Legal Disclaimer)

def generate_auto_embed_links(tmdb_id, media_type="movie"):
    if media_type == "tv":
        watch_url = f"https://vidlink.pro/tv/{tmdb_id}/1/1"
        download_url = f"https://player.autoembed.cc/embed/tv/{tmdb_id}/1/1"
    else:
        watch_url = f"https://vidlink.pro/movie/{tmdb_id}"
        download_url = f"https://player.autoembed.cc/embed/movie/{tmdb_id}"
    return watch_url, download_url

def send_telegram_broadcast(title, category, post_id, poster_url):
    s = get_settings_dict()
    if not s.get('auto_tg_post_enabled') or not s.get('tg_bot_token') or not s.get('tg_channel_id'):
        return False
    try:
        site_url = request.host_url.rstrip('/')
        post_link = f"{site_url}/post/{post_id}"
        caption = f"🎬 <b>{title}</b>\n📁 Category: #{category.replace(' ', '')}\n\n⚡ <i>Watch Online & Fast HD Download Available Now on CineStream Pro!</i>\n\n🔗 <b>Watch/Download Here:</b>\n{post_link}"
        api_url = f"https://api.telegram.org/bot{s['tg_bot_token']}/sendPhoto"
        payload = urllib.parse.urlencode({
            'chat_id': s['tg_channel_id'],
            'photo': poster_url or "https://pngimg.com/uploads/anime/anime_PNG65.png",
            'caption': caption,
            'parse_mode': 'HTML'
        }).encode('utf-8')
        req = urllib.request.Request(api_url, data=payload, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=5) as res:
            return res.status == 200
    except Exception:
        return False

def tmdb_live_search_query(query, media_type="movie"):
    try:
        encoded_q = urllib.parse.quote(query.strip())
        url = f"https://api.themoviedb.org/3/search/{media_type}?api_key={TMDB_API_KEY}&query={encoded_q}&page=1"
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=5) as response:
            data = json.loads(response.read().decode('utf-8'))
            results = data.get('results', [])[:6]
            suggestions = []
            for item in results:
                title = item.get('title') or item.get('name')
                rel_date = item.get('release_date') or item.get('first_air_date') or ''
                year = rel_date.split('-')[0] if rel_date else ''
                poster = f"https://image.tmdb.org/t/p/w92{item.get('poster_path')}" if item.get('poster_path') else "https://via.placeholder.com/40x60"
                suggestions.append({'id': item.get('id'), 'title': title, 'year': year, 'poster': poster})
            return suggestions
    except Exception:
        return []

def tmdb_smart_fetch_details(tmdb_id, media_type="movie"):
    try:
        url = f"https://api.themoviedb.org/3/{media_type}/{tmdb_id}?api_key={TMDB_API_KEY}&append_to_response=credits"
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=8) as response:
            data = json.loads(response.read().decode('utf-8'))
            title = data.get('title') or data.get('name')
            poster = f"https://image.tmdb.org/t/p/w500{data.get('poster_path')}" if data.get('poster_path') else ""
            banner = f"https://image.tmdb.org/t/p/w1280{data.get('backdrop_path')}" if data.get('backdrop_path') else ""
            rating = str(round(data.get('vote_average', 0), 1))
            release_date = data.get('release_date') or data.get('first_air_date') or ''
            year = release_date.split('-')[0] if release_date else ''
            overview = data.get('overview', '')
            cast_str = ", ".join([c['name'] for c in data.get('credits', {}).get('cast', [])[:5]])
            genres = ", ".join([g['name'] for g in data.get('genres', [])])
            auto_watch, auto_down = generate_auto_embed_links(tmdb_id, media_type=media_type)
            
            story_details = f"• Movie Title: {title}\n• Release Year: {year}\n• IMDb Rating: ⭐ {rating}/10\n• Genre: {genres}\n• Star Cast: {cast_str}\n\nStoryline: In a world where cinematic universes collide, '{title}' brings an extraordinary journey filled with intense emotions, breathtaking visuals, and a gripping plot that keeps you on the edge of your seat. {overview}\n\nReview & Analysis: Critics have praised the direction, character development, and background score, making it a must-watch masterpiece of the year. Experience the thrill in full HD clarity right here!"
            
            return {
                'title': title, 'poster': poster, 'banner_img': banner,
                'imdb_rating': rating, 'release_year': year, 'details': story_details,
                'watch_link': auto_watch, 'download_link': auto_down,
                'seo_title': f"{title} ({year}) Full Movie Download HD 1080p 720p [Hindi Dubbed]",
                'seo_desc': f"Watch & Download {title} ({year}) in HD 1080p/720p high-speed links on CineStream Pro.",
                'seo_keywords': f"{title}, {title} download, {title} hindi dubbed, #{title.replace(' ','').lower()}, #cinestream"
            }
    except Exception: return None

def calculate_studio_meta_analytics(time_filter='28_days'):
    conn = sqlite3.connect('cineverse.db')
    cursor = conn.cursor()
    days_limit = 28
    if time_filter == 'today': days_limit = 1
    elif time_filter == '7_days': days_limit = 7
    elif time_filter == '90_days': days_limit = 90
    cursor.execute("SELECT DATE(created_at) as log_date, COUNT(*) as views FROM traffic_logs WHERE created_at >= DATE('now', ?) GROUP BY DATE(created_at) ORDER BY log_date ASC", (f'-{days_limit} days',))
    timeline_rows = cursor.fetchall()
    cursor.execute("SELECT CASE WHEN referer LIKE '%google%' THEN 'Google Search' WHEN referer LIKE '%t.me%' OR referer LIKE '%telegram%' THEN 'Telegram' WHEN referer LIKE '%facebook%' OR referer LIKE '%instagram%' THEN 'Meta (FB/IG)' ELSE 'Direct / Bookmark' END as source, COUNT(*) as cnt FROM traffic_logs GROUP BY source ORDER BY cnt DESC")
    sources_data = cursor.fetchall()
    cursor.execute("SELECT * FROM posts")
    posts = [row_to_post(r) for r in cursor.fetchall()]
    total_views = sum(int(p['views']) for p in posts if p and 'views' in p)
    total_clicks = sum(int(p['clicks']) for p in posts if p and 'clicks' in p)
    conn.close()
    return {
        'dates_labels': json.dumps([r[0] for r in timeline_rows] if timeline_rows else ["Today"]),
        'views_series': json.dumps([r[1] for r in timeline_rows] if timeline_rows else [0]),
        'source_labels': json.dumps([s[0] for s in sources_data] if sources_data else ['Direct']),
        'source_counts': json.dumps([s[1] for s in sources_data] if sources_data else [1]),
        'total_views': total_views, 'total_clicks': total_clicks,
        'est_revenue': round((total_views / 1000) * 1.50, 2),
        'ctr': round((total_clicks / total_views * 100), 2) if total_views > 0 else 0.0,
        'broken_links_count': sum(1 for p in posts if not p['download_link'] or p['download_link'] == '#'),
        'seo_missing_count': sum(1 for p in posts if not p['seo_keywords'])
    }

def format_details_to_html(text, banner_url="", default_poster=""):
    if not text or not isinstance(text, str): return ""
    lines = text.split('\n')
    html_lines = []
    in_box = False
    display_img = banner_url if banner_url else default_poster
    if display_img:
        html_lines.append(f'<div style="margin:14px 0; text-align:center;"><img src="{display_img}" style="width:100%; max-height:360px; object-fit:cover; border-radius:14px; border:1px solid rgba(255,42,95,0.4); box-shadow:0 0 25px rgba(255,42,95,0.25);"></div>')

    for line in lines:
        line_str = line.strip()
        if not line_str:
            if in_box: html_lines.append('</div>'); in_box = False
            html_lines.append('<br>')
            continue
        if line_str.startswith('•') and ':' in line_str:
            if not in_box:
                html_lines.append('<div style="background: rgba(30, 41, 59, 0.7); backdrop-filter: blur(10px); padding:16px; border-radius:12px; border:1px solid rgba(255,255,255,0.08); margin:14px 0;">')
                in_box = True
            parts = line_str.split(':', 1)
            html_lines.append(f'<p style="margin:6px 0; font-size:0.9rem; color:#cbd5e1;"><strong style="color:#ff2a5f;"><i class="fa-solid fa-angle-right" style="font-size:0.7rem;"></i> {parts[0].strip()}:</strong> <span style="color:#f1f5f9;">{parts[1].strip() if len(parts)>1 else ""}</span></p>')
        elif line_str.startswith('Storyline:') or line_str.startswith('Review & Analysis:'):
            if in_box: html_lines.append('</div>'); in_box = False
            parts = line_str.split(':', 1)
            html_lines.append(f'<div style="margin-top:16px; background:rgba(15, 23, 42, 0.8); padding:16px; border-radius:12px; border-left:4px solid #ff2a5f;"><p style="font-size:0.95rem; color:#e2e8f0; line-height:1.6;"><strong style="color:#38bdf8;"><i class="fa-solid fa-book-open"></i> {parts[0].strip()}:</strong> {parts[1].strip() if len(parts)>1 else ""}</p></div>')
        else:
            if in_box: html_lines.append('</div>'); in_box = False
            html_lines.append(f'<p style="margin:6px 0; font-size:0.92rem; color:#cbd5e1; line-height:1.6;">{line_str}</p>')
    if in_box: html_lines.append('</div>')
    return "".join(html_lines)

BASE_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>{% block title %}CineStream Pro | Premium HD Streaming Engine{% endblock %}</title>
    
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800;900&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">

    {% if settings.ad_script %}{{ settings.ad_script | safe }}{% endif %}
    {% if settings.popunder_script %}{{ settings.popunder_script | safe }}{% endif %}
    
    <style>
        * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
        body { margin: 0; font-family: 'Inter', sans-serif; background: #070a13; color: #f1f5f9; font-size: 14px; min-height: 100vh; overflow-x: hidden; display:flex; flex-direction:column; }
        h1, h2, h3, h4, .logo, .tab-btn, .btn { font-family: 'Plus Jakarta Sans', sans-serif; }
        .announcement { background: linear-gradient(90deg, #ff2a5f, #7c3aed, #06b6d4); color: white; text-align: center; padding: 8px 12px; font-size: 0.8rem; font-weight: 700; }
        header { text-align: center; padding: 22px 10px 18px 10px; background: rgba(15, 23, 42, 0.85); border-bottom: 1px solid rgba(255,42,95,0.3); position: relative; backdrop-filter: blur(12px); }
        h1.logo { font-size: 2.3rem; margin: 0; color: #fff; font-weight:900; }
        h1.logo span { color: #ff2a5f; }
        .subtitle { font-size: 0.72rem; color: #38bdf8; letter-spacing: 2px; font-weight: 700; text-transform:uppercase; margin-top:3px; }
        nav { display: flex; align-items: center; gap: 10px; padding: 12px 14px; background: rgba(11, 15, 25, 0.95); position: sticky; top: 0; z-index: 100; overflow-x: auto; white-space: nowrap; border-bottom:1px solid rgba(255,255,255,0.05); }
        nav::-webkit-scrollbar { display: none; }
        nav a { color: #94a3b8; text-decoration: none; font-weight: 600; font-size: 0.82rem; padding: 8px 16px; border-radius: 20px; background: rgba(30, 41, 59, 0.6); border:1px solid rgba(255,255,255,0.08); flex-shrink: 0; transition:all 0.3s ease; }
        nav a:hover, nav a.active { background: #ff2a5f; color: #fff; border-color:#ff2a5f; box-shadow:0 0 15px rgba(255,42,95,0.4); }
        .search-container { position: relative; width: 100%; max-width: 980px; margin: auto; padding: 14px 12px 0 12px; }
        .search-box { width: 100%; padding: 14px 20px; border-radius: 30px; border: 1px solid rgba(255,42,95,0.4); outline: none; background: rgba(15, 23, 42, 0.9); color: #fff; font-size:0.9rem; }
        .search-results { position: absolute; top: 100%; left: 12px; right: 12px; background: rgba(15, 23, 42, 0.98); border-radius: 12px; margin-top: 6px; display: none; flex-direction: column; max-height: 300px; overflow-y: auto; z-index: 101; border: 1px solid rgba(255,255,255,0.1); }
        .search-results a { padding: 10px 14px; color: #e2e8f0; text-decoration: none; border-bottom: 1px solid rgba(255,255,255,0.05); font-size: 0.88rem; display: flex; align-items: center; gap: 12px;}
        .search-results img { width: 36px; height: 48px; object-fit: cover; border-radius: 6px; }
        .float-tg { position: fixed; bottom: 20px; right: 20px; background: linear-gradient(135deg, #0088cc, #00b4d8); color: white; width: 52px; height: 50px; border-radius: 50%; display: flex; justify-content: center; align-items: center; font-size: 22px; box-shadow: 0 4px 20px rgba(0,136,204,0.6); text-decoration: none; z-index: 1000; }
        .admin-link { position: absolute; top: 14px; right: 14px; color: #94a3b8; text-decoration: none; font-size: 0.78rem; background: rgba(255,255,255,0.06); padding: 6px 14px; border-radius: 20px; font-weight: 600; border:1px solid rgba(255,255,255,0.1); }
        .container { max-width: 1020px; margin: 18px auto; padding: 0 12px; flex:1; width:100%; }
        
        footer { background: #05070e; border-top: 1px solid rgba(255,255,255,0.06); padding: 25px 15px; text-align: center; color: #64748b; font-size: 0.78rem; line-height: 1.6; margin-top: 40px; }
        footer span { color: #94a3b8; font-weight: 600; }
        
        #adblock-overlay { display: none; position: fixed; top:0; left:0; width:100%; height:100%; background:rgba(7,10,19,0.97); z-index:99999; backdrop-filter:blur(12px); justify-content:center; align-items:center; text-align:center; padding:20px; }
        .adblock-card { background:#0f172a; border:2px solid #ff2a5f; padding:30px; border-radius:18px; max-width:450px; box-shadow:0 0 35px rgba(255,42,95,0.4); }
        {% block extra_css %}{% endblock %}
    </style>
</head>
<body>
    <div id="adblock-overlay"><div class="adblock-card"><h2 style="color:#ff2a5f; margin-top:0;"><i class="fa-solid fa-shield-halved"></i> AdBlock Shield Active</h2><p style="color:#cbd5e1;">Please disable your AdBlocker extension to access CineStream Pro streaming servers.</p><button onclick="window.location.reload()" style="background:#ff2a5f; color:white; border:none; padding:12px 24px; border-radius:8px; cursor:pointer; font-weight:bold;">Refresh Page</button></div></div>
    
    {% if settings.announcement %}<div class="announcement"><i class="fa-solid fa-bolt"></i> {{ settings.announcement }}</div>{% endif %}
    <header>
        <a href="/admin" class="admin-link"><i class="fa-solid fa-sliders"></i> Studio</a>
        <h1 class="logo">Cine<span>Stream</span></h1>
        <div class="subtitle"><i class="fa-solid fa-film"></i> Anime • Movies • Web Series</div>
    </header>
    <div class="search-container"><input type="text" class="search-box" id="searchInput" placeholder="🔍 Instant Search Movies, Anime, Series..." onkeyup="liveSearch()"><div class="search-results" id="searchResults"></div></div>
    <nav><a href="/"><i class="fa-solid fa-house"></i> Home</a><a href="/?category=Hindi Anime"><i class="fa-solid fa-fire"></i> 🔥 Anime</a><a href="/?category=Hindi Movies"><i class="fa-solid fa-clapperboard"></i> Hindi Movies</a><a href="/?category=Web Series"><i class="fa-solid fa-tv"></i> Web Series</a><a href="/?category=Korean Drama"><i class="fa-solid fa-masks-theater"></i> K-Drama</a></nav>
    <div class="container">{% block content %}{% endblock %}</div>
    
    {% if settings.tg_link %}<a href="{{ settings.tg_link }}" target="_blank" class="float-tg"><i class="fa-brands fa-telegram"></i></a>{% endif %}
    
    <footer>
        <div style="max-width:900px; margin:auto;">
            <p><strong>⚖️ Legal Disclaimer & Copyright Fair Use Notice:</strong> CineStream Pro does not host, upload, or distribute any video files, films, or copyrighted media on its servers. All contents are provided by non-affiliated third-party platforms. This website operates purely as an educational, informational search engine and review blog indexing publicly available media under <strong>Section 107 of the Copyright Act 1976 (Fair Use Doctrine)</strong> for educational, critique, and commentary purposes. All trademarks and logos belong to their respective copyright owners.</p>
            <p>© 2026 <span>CineStream Pro</span>. All Rights Reserved.</p>
        </div>
    </footer>

    <script>
        function liveSearch() {
            let q = document.getElementById('searchInput').value, res = document.getElementById('searchResults');
            if (q.length < 2) { res.style.display = 'none'; return; }
            fetch('/api/search?q=' + encodeURIComponent(q)).then(r => r.json()).then(data => {
                res.innerHTML = '';
                if (data.length > 0) { data.forEach(item => { res.innerHTML += `<a href="/post/${item.id}"><img src="${item.poster}"> <span>${item.title}</span></a>`; }); res.style.display = 'flex'; }
                else { res.innerHTML = '<div style="padding:12px; color:#888;">No results found</div>'; res.style.display = 'flex'; }
            });
        }
        document.addEventListener('click', e => { if (!e.target.closest('.search-container')) { let s = document.getElementById('searchResults'); if(s) s.style.display = 'none'; } });
    </script>
</body></html>
"""
# CineStream Pro Studio - Part 3/6
# (Frontend Card Views, Multi-Server Switcher & Gateway Page)

HOME_HTML = """
{% extends "base.html" %}
{% block extra_css %}
    .grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; }
    @media (min-width: 640px) { .grid { grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 20px; } }
    .post-card { background: rgba(15, 23, 42, 0.7); border-radius: 14px; overflow: hidden; text-decoration:none; color:inherit; display:flex; flex-direction:column; border:1px solid rgba(255,255,255,0.08); transition:0.3s; }
    .post-card:hover { border-color:#ff2a5f; box-shadow:0 0 20px rgba(255,42,95,0.25); transform:translateY(-3px); }
    .post-card img { width: 100%; height: 230px; object-fit: cover; }
    .card-content { padding: 12px; display:flex; flex-direction:column; flex-grow:1; justify-content:space-between;}
    .card-title { font-size: 0.92rem; margin: 0 0 6px 0; color: #f8fafc; font-weight:700; line-height:1.3; }
    .stats { font-size: 0.72rem; color: #38bdf8; border-top:1px solid rgba(255,255,255,0.05); padding-top:8px; font-weight:600; display:flex; justify-content:space-between;}
{% endblock %}
{% block content %}
    <div class="grid">
        {% for p in posts %}
        <a href="/post/{{ p.id }}" class="post-card">
            <img src="{{ p.poster }}" alt="{{ p.title }}">
            <div class="card-content">
                <div>
                    <span style="font-size:0.65rem; color:#ff2a5f; font-weight:800; text-transform:uppercase;">{{ p.category }}</span>
                    <h2 class="card-title">{{ p.title }}</h2>
                </div>
                <div class="stats">
                    <span><i class="fa-solid fa-eye"></i> {{ p.views }} Views</span>
                    <span><i class="fa-solid fa-download"></i> {{ p.clicks }} Downloads</span>
                </div>
            </div>
        </a>
        {% endfor %}
    </div>
{% endblock %}
"""

POST_HTML = """
{% extends "base.html" %}
{% block title %}{{ p.seo_title or p.title }}{% endblock %}
{% block og_title %}{{ p.seo_title or p.title }}{% endblock %}
{% block og_image %}{{ p.poster }}{% endblock %}

{% block extra_css %}
    .single-post { background: rgba(15, 23, 42, 0.85); border-radius: 16px; padding: 18px; display: flex; flex-direction: column; gap: 18px; border: 1px solid rgba(255,255,255,0.08); }
    @media (min-width: 640px) { .single-post { flex-direction: row; } }
    .post-img { width: 100%; max-width: 320px; border-radius: 12px; object-fit: cover; margin: auto; }
    .btn-group { display: flex; gap: 10px; margin-bottom:12px; }
    .btn { flex: 1; padding: 12px; border-radius: 10px; text-decoration: none; font-weight: bold; color: white; text-align:center; font-size: 0.9rem;}
    .btn-down { background: linear-gradient(135deg, #10b981, #059669); }
    .btn-tg { background: linear-gradient(135deg, #0088cc, #00b4d8); display: block; width: 100%; text-align: center; padding: 12px; border-radius: 10px; color: white; font-weight: bold; text-decoration: none; margin-bottom: 15px; box-shadow: 0 4px 15px rgba(0,136,204,0.3); font-family: 'Plus Jakarta Sans', sans-serif;}

    .server-btn { background: #1e293b; border: 1px solid #38bdf8; color: #38bdf8; padding: 8px 14px; border-radius: 6px; font-weight: bold; cursor: pointer; text-decoration: none; display: inline-block; margin: 4px; font-size: 0.8rem; }
    .server-btn.active { background: #ff2a5f; color: white; border-color: #ff2a5f; }
    .player-frame { width: 100%; height: 380px; border: none; border-radius: 12px; background: #000; margin-bottom: 15px; }

    .fake-player { position: relative; width: 100%; height: 220px; background: #000; border-radius: 12px; overflow: hidden; display: flex; justify-content: center; align-items: center; border: 1px solid rgba(255,42,95,0.4); margin-bottom: 20px; cursor: pointer; }
    .fake-player img { width: 100%; height: 100%; object-fit: cover; opacity: 0.6; }
    .play-btn { position: absolute; width: 60px; height: 60px; background: #ff2a5f; border-radius: 50%; display: flex; justify-content: center; align-items: center; font-size: 24px; box-shadow: 0 0 20px rgba(255,42,95,0.8); }

    .ep-card { background: rgba(30, 41, 59, 0.6); border-radius: 10px; padding: 12px; margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center; }
    .ep-btn { padding: 6px 12px; border-radius: 6px; font-size: 0.8rem; font-weight: bold; color: white; text-decoration: none; }
{% endblock %}
{% block content %}
    <div class="single-post">
        <img src="{{ p.poster }}" class="post-img" alt="{{ p.title }}">
        <div style="flex:1;">
            <h1 style="color:#fff; margin-top:0;">{{ p.title }}</h1>
            <div style="color:#38bdf8; font-size:0.8rem; margin-bottom:15px;"><i class="fa-solid fa-folder-open"></i> {{ p.category }} | <i class="fa-solid fa-eye"></i> {{ p.views }} Views</div>

            {% if settings.fake_player_ad_enabled %}
            <div class="fake-player" onclick="triggerFakePlayerAd('{{ p.id }}')">
                <img src="{{ p.poster }}">
                <div class="play-btn"><i class="fa-solid fa-play"></i></div>
            </div>
            {% endif %}

            <!-- Yomovies & Vegamovies Style Multi-Server Switcher -->
            <div style="background: rgba(30,41,59,0.7); padding: 12px; border-radius: 12px; margin-bottom: 15px;">
                <div style="font-size: 0.8rem; color: #cbd5e1; margin-bottom: 6px;"><i class="fa-solid fa-server"></i> Select Streaming Server (Yomovies Style):</div>
                <div>
                    <button class="server-btn active" onclick="changeServer('{{ p.watch_link }}', this)">Server 1 (VidLink HD)</button>
                    <button class="server-btn" onclick="changeServer('https://player.autoembed.cc/embed/movie/{{ p.tmdb_id }}', this)">Server 2 (AutoEmbed)</button>
                    <button class="server-btn" onclick="changeServer('https://vidsrc.me/embed/movie?tmdb={{ p.tmdb_id }}', this)">Server 3 (VidSrc)</button>
                </div>
            </div>

            <!-- Embedded Multi-Server Player -->
            <iframe id="mainPlayer" src="{{ p.watch_link }}" class="player-frame" allowfullscreen></iframe>

            {% if not episodes %}
            <div class="btn-group">
                <a href="/track/{{ p.id }}/download" target="_blank" class="btn btn-down"><i class="fa-solid fa-download"></i> Direct Fast Download (Paid Link)</a>
            </div>
            {% endif %}

            {% if settings.tg_link %}
            <a href="{{ settings.tg_link }}" target="_blank" class="btn-tg"><i class="fa-brands fa-telegram"></i> Join Official Telegram Channel</a>
            {% endif %}

            <div>{{ formatted_details | safe }}</div>

            {% if episodes %}
            <div style="margin-top:20px;">
                <h3 style="color:#ff2a5f;"><i class="fa-solid fa-list-ul"></i> Episodes List</h3>
                {% for ep in episodes %}
                <div class="ep-card">
                    <span>{% if ep[2] %}Ep {{ ep[2] }}: {% endif %}{{ ep[3] }}</span>
                    <div>
                        {% if ep[4] %}<a href="{{ ep[4] }}" target="_blank" class="ep-btn" style="background:#ff2a5f;"><i class="fa-solid fa-play"></i> Watch</a>{% endif %}
                        {% if ep[5] %}<a href="{{ ep[5] }}" target="_blank" class="ep-btn" style="background:#10b981;"><i class="fa-solid fa-download"></i> Download</a>{% endif %}
                    </div>
                </div>
                {% endfor %}
            </div>
            {% endif %}
        </div>
    </div>

    <script>
        function changeServer(url, btn) {
            document.getElementById('mainPlayer').src = url;
            document.querySelectorAll('.server-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
        }

        function triggerFakePlayerAd(postId) {
            {% if settings.direct_ad_link %}
                window.open("{{ settings.direct_ad_link }}", "_blank");
            {% endif %}
            document.querySelector('.fake-player').style.display = 'none';
        }
    </script>
{% endblock %}
"""

GATEWAY_HTML = """
<!DOCTYPE html>
<html>
<head>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Generating Secure Link | CineStream Pro</title>
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@600;800&family=Inter:wght@400;600&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
    {% if settings.ad_script %}{{ settings.ad_script | safe }}{% endif %}
    {% if settings.popunder_script %}{{ settings.popunder_script | safe }}{% endif %}
    <style>
        body { background: #070a13; color: #fff; font-family: 'Inter', sans-serif; text-align: center; padding: 40px 15px; }
        .card { background: rgba(15, 23, 42, 0.9); border: 1px solid rgba(255,42,95,0.4); max-width: 480px; margin: auto; padding: 30px; border-radius: 16px; box-shadow:0 0 25px rgba(255,42,95,0.2); }
        .timer-box { font-family: 'Plus Jakarta Sans'; font-size: 2.8rem; color: #ff2a5f; margin: 20px 0; font-weight: bold; }
        .btn-ready { display: none; background: #10b981; color: white; padding: 14px 28px; border-radius: 10px; text-decoration: none; font-weight: bold; font-family: 'Plus Jakarta Sans'; }
    </style>
</head>
<body>
    <div class="card">
        <h2 style="color:#38bdf8; font-family:'Plus Jakarta Sans'; margin-top:0;"><i class="fa-solid fa-bolt"></i> Fast Cloud Server Download</h2>
        <p style="color:#cbd5e1; font-size:0.88rem;">Your secure link is generating. Please wait...</p>
        
        <div class="timer-box" id="timer">{{ settings.gateway_timer_sec }}</div>

        {% if settings.direct_ad_link %}
        <div style="margin:15px 0;">
            <a href="{{ settings.direct_ad_link }}" target="_blank" style="color:#ff2a5f; text-decoration:underline; font-size:0.8rem; font-weight:bold;">🔥 Sponsored Premium Download Link</a>
        </div>
        {% endif %}

        <a href="{{ target_url }}" id="finalBtn" class="btn-ready"><i class="fa-solid fa-rocket"></i> Access Final Download Link</a>
    </div>

    <script>
        let sec = {{ settings.gateway_timer_sec }};
        let interval = setInterval(function() {
            sec--;
            document.getElementById('timer').innerText = sec;
            if(sec <= 0) {
                clearInterval(interval);
                document.getElementById('timer').style.display = 'none';
                document.getElementById('finalBtn').style.display = 'inline-block';
            }
        }, 1000);
    </script>
</body>
</html>
"""
# CineStream Pro Studio - Part 4/6
# (Chart.js Creator Studio & AI Monetization Coach)

ADMIN_HTML = """
<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>YouTube Studio & Meta Suite Pro</title>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@600;800&family=Inter:wght@400;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<style>
    body { background:#070a13; color:#f1f5f9; font-family:'Inter', sans-serif; margin:0; padding:12px; font-size:14px; }
    h1, h2, h3, .tab-btn, .btn { font-family: 'Plus Jakarta Sans', sans-serif; }
    .dashboard { max-width: 1050px; margin: auto; }
    .header { display: flex; justify-content: space-between; align-items: center; border-bottom: 2px solid #ff2a5f; padding-bottom: 10px; margin-bottom:15px;}
    .btn { padding: 8px 12px; border-radius: 6px; text-decoration: none; font-weight: bold; color: white; display:inline-block; border:none; cursor:pointer; font-size:0.8rem;}
    .btn-red { background: #ff2a5f; } .btn-dark { background: #1e293b; } .btn-green { background: #10b981; } .btn-blue { background: #38bdf8; color:#000; }
    
    .studio-tabs { display: flex; gap: 8px; border-bottom: 1px solid rgba(255,255,255,0.1); margin-bottom: 18px; overflow-x: auto; white-space: nowrap; }
    .tab-btn { background: rgba(30, 41, 59, 0.6); color: #94a3b8; padding: 10px 16px; border-radius: 8px 8px 0 0; cursor: pointer; font-weight: bold; font-size:0.8rem;}
    .tab-btn.active { background: #ff2a5f; color: #fff; }
    .tab-content { display: none; } .tab-content.active { display: block; }
    
    .stats-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; margin-bottom: 15px; }
    @media (min-width: 640px) { .stats-grid { grid-template-columns: repeat(4, 1fr); } }
    .stat-card { background: rgba(15, 23, 42, 0.85); padding: 14px; border-radius: 12px; border-bottom: 3px solid #ff2a5f; border: 1px solid rgba(255,255,255,0.05); }
    .stat-card h3 { margin:0; font-size:0.72rem; color:#94a3b8; text-transform:uppercase; }
    .stat-card h1 { margin:5px 0 0 0; font-size:1.5rem; color:#fff; }
    
    .chart-box { background: rgba(15, 23, 42, 0.85); border: 1px solid rgba(255,255,255,0.08); padding: 16px; border-radius: 12px; margin-bottom: 15px; }
    .diag-box { background: rgba(15, 23, 42, 0.8); border: 1px solid rgba(255,255,255,0.08); padding: 16px; border-radius: 10px; margin-bottom: 15px; }
    .switch-group { display: flex; justify-content: space-between; align-items: center; padding: 10px 0; border-bottom: 1px solid rgba(255,255,255,0.05); }
    input[type="text"], input[type="number"], textarea, select { width: 100%; padding: 8px; border: 1px solid rgba(255,255,255,0.1); background:rgba(30,41,59,0.6); color:#fff; border-radius: 6px; margin: 4px 0 10px 0; box-sizing:border-box; }
</style></head>
<body>
    <div class="dashboard">
        <div class="header">
            <h1 style="color:#ff2a5f; margin:0; font-size:1.4rem;"><i class="fa-solid fa-chart-line"></i> Creator Studio Pro v7</h1>
            <div>
                <a href="/add" class="btn btn-red">+ New Post</a>
                <a href="/admin/import_tmdb/trending_anime" class="btn btn-blue">⚡ Import Anime</a>
                <a href="/" class="btn btn-dark" target="_blank">View Site</a>
                <a href="/logout" class="btn" style="background:#64748b;">Logout</a>
            </div>
        </div>

        <div class="diag-box" style="border-color:#10b981; background:rgba(16,185,129,0.08);">
            <h3 style="color:#10b981; margin-top:0;"><i class="fa-solid fa-robot"></i> AI Monetization Coach Guide (How Site Makes Money)</h3>
            <div style="font-size:0.86rem; color:#e2e8f0; line-height:1.6;">
                <strong>1. Shortener API (GPLinks):</strong> Downloader clicks -> Converted to shortened URL -> $3 - $10 CPM.<br>
                <strong>2. Auto Embed Stream Link:</strong> TMDb Select -> Auto generates working streaming/download embed links.<br>
                <strong>3. Fake Player Engine:</strong> User clicks play button -> Direct Ad link opens -> Instant $eCPM Boost.<br>
                <strong>4. Gateway Timer Ads:</strong> User waits 5s -> Banner/Popunder Impression triggers -> Multi-network revenue.
            </div>
        </div>
        
        <div class="studio-tabs">
            <div class="tab-btn active" onclick="switchTab('analytics')"><i class="fa-solid fa-chart-pie"></i> Visual Analytics</div>
            <div class="tab-btn" onclick="switchTab('shortener')" style="color:#10b981;"><i class="fa-solid fa-link"></i> Dynamic Shortener API</div>
            <div class="tab-btn" onclick="switchTab('automation')" style="color:#0088cc;"><i class="fa-brands fa-telegram"></i> Telegram Bot & DMCA</div>
            <div class="tab-btn" onclick="switchTab('monetization')"><i class="fa-solid fa-sack-dollar"></i> Monetization Settings</div>
            <div class="tab-btn" onclick="switchTab('content')"><i class="fa-solid fa-folder-tree"></i> Manage Content</div>
        </div>

        <!-- 1. YOUTUBE STUDIO VISUAL CHARTS -->
        <div id="analytics" class="tab-content active">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
                <h3 style="margin:0; color:#ff2a5f;">📈 Performance Overview</h3>
                <select onchange="location = '?filter=' + this.value;" style="width:140px; margin:0;">
                    <option value="28_days">Last 28 Days</option>
                    <option value="7_days">Last 7 Days</option>
                    <option value="today">Today</option>
                </select>
            </div>

            <div class="stats-grid">
                <div class="stat-card" style="border-color:#38bdf8;"><h3>Total Views</h3><h1>{{ diag.total_views }}</h1></div>
                <div class="stat-card" style="border-color:#10b981;"><h3>Est. Revenue ($)</h3><h1 style="color:#10b981;">${{ diag.est_revenue }}</h1></div>
                <div class="stat-card" style="border-color:#ff2a5f;"><h3>Total Downloads</h3><h1>{{ diag.total_clicks }}</h1></div>
                <div class="stat-card" style="border-color:#f59e0b;"><h3>Click CTR %</h3><h1>{{ diag.ctr }}%</h1></div>
            </div>

            <div class="chart-box">
                <h3 style="color:#38bdf8; margin-top:0; font-size:0.95rem;">📈 Views Timeline Chart</h3>
                <canvas id="viewsChart" height="110"></canvas>
            </div>

            <div class="chart-box">
                <h3 style="color:#ff2a5f; margin-top:0; font-size:0.95rem;">🌐 Meta & Traffic Sources</h3>
                <canvas id="sourceChart" height="110"></canvas>
            </div>
        </div>

        <!-- 2. DYNAMIC LINK SHORTENER API -->
        <div id="shortener" class="tab-content">
            <form action="/update_monetization_settings" method="post">
                <div class="diag-box" style="border-color:#10b981;">
                    <h3 style="color:#10b981; margin-top:0;">🔗 Dynamic Link Shortener API Integration (GPLinks)</h3>
                    
                    <div class="switch-group">
                        <div><strong>Enable Dynamic Link Shortener API</strong></div>
                        <select name="shortener_enabled" style="width:120px;">
                            <option value="1" {% if settings.shortener_enabled %}selected{% endif %}>ENABLED</option>
                            <option value="0" {% if not settings.shortener_enabled %}selected{% endif %}>DISABLED</option>
                        </select>
                    </div>

                    <label>Shortener API Endpoint URL:</label>
                    <input type="text" name="shortener_api_url" value="{{ settings.shortener_api_url or 'https://gplinks.in/api' }}">

                    <label>Shortener Account API Key:</label>
                    <input type="text" name="shortener_api_key" value="{{ settings.shortener_api_key or '' }}" placeholder="Enter GPLinks API Key">

                    <button type="submit" class="btn btn-green" style="margin-top:10px; width:100%; padding:12px;">💾 Save Shortener API Settings</button>
                </div>
            </form>
        </div>

        <!-- 3. TELEGRAM BOT & AUTOMATION -->
        <div id="automation" class="tab-content">
            <form action="/update_monetization_settings" method="post">
                <div class="diag-box" style="border-color:#0088cc;">
                    <h3 style="color:#0088cc; margin-top:0;">✈️ Telegram Auto-Post Bot Settings</h3>
                    <label>Telegram Bot Token (from @BotFather):</label>
                    <input type="text" name="tg_bot_token" value="{{ settings.tg_bot_token }}">

                    <label>Telegram Channel Chat ID:</label>
                    <input type="text" name="tg_channel_id" value="{{ settings.tg_channel_id }}">

                    <div class="switch-group">
                        <div><strong>Enable Telegram Auto-Posting</strong></div>
                        <select name="auto_tg_post_enabled" style="width:120px;">
                            <option value="1" {% if settings.auto_tg_post_enabled %}selected{% endif %}>ENABLED</option>
                            <option value="0" {% if not settings.auto_tg_post_enabled %}selected{% endif %}>DISABLED</option>
                        </select>
                    </div>

                    <div class="switch-group">
                        <div><strong>DMCA Link Shield (Base64 Encryption)</strong></div>
                        <select name="dmca_shield_enabled" style="width:120px;">
                            <option value="1" {% if settings.dmca_shield_enabled %}selected{% endif %}>ENABLED</option>
                            <option value="0" {% if not settings.dmca_shield_enabled %}selected{% endif %}>DISABLED</option>
                        </select>
                    </div>
                    <button type="submit" class="btn btn-blue" style="margin-top:10px; width:100%; padding:12px;">💾 Save Automation Settings</button>
                </div>
            </form>
        </div>

        <!-- 4. MONETIZATION CONTROL PANEL -->
        <div id="monetization" class="tab-content">
            <form action="/update_monetization_settings" method="post">
                <div class="diag-box" style="border-color:#10b981;">
                    <h3 style="color:#10b981; margin-top:0;">🔥 High Earning Feature Switches</h3>
                    
                    <div class="switch-group">
                        <div><strong>1. Smart Link Gateway Timer</strong></div>
                        <select name="link_gateway_enabled" style="width:120px;">
                            <option value="1" {% if settings.link_gateway_enabled %}selected{% endif %}>ENABLED</option>
                            <option value="0" {% if not settings.link_gateway_enabled %}selected{% endif %}>DISABLED</option>
                        </select>
                    </div>

                    <div class="switch-group">
                        <div><strong>2. Anti-AdBlocker Detection Shield</strong></div>
                        <select name="adblock_detector_enabled" style="width:120px;">
                            <option value="1" {% if settings.adblock_detector_enabled %}selected{% endif %}>ENABLED</option>
                            <option value="0" {% if not settings.adblock_detector_enabled %}selected{% endif %}>DISABLED</option>
                        </select>
                    </div>

                    <div class="switch-group">
                        <div><strong>3. Fake Player Click Engine</strong></div>
                        <select name="fake_player_ad_enabled" style="width:120px;">
                            <option value="1" {% if settings.fake_player_ad_enabled %}selected{% endif %}>ENABLED</option>
                            <option value="0" {% if not settings.fake_player_ad_enabled %}selected{% endif %}>DISABLED</option>
                        </select>
                    </div>
                </div>

                <div class="diag-box">
                    <label style="color:#ff2a5f;">🌐 Global Default Download Link:</label>
                    <input type="text" name="global_download_link" value="{{ settings.global_download_link }}">

                    <label>Direct Ad Link:</label>
                    <input type="text" name="direct_ad_link" value="{{ settings.direct_ad_link }}">

                    <label>Banner Ad Script:</label>
                    <textarea name="ad_script" rows="2">{{ settings.ad_script }}</textarea>

                    <label>Popunder JS Script:</label>
                    <textarea name="popunder_script" rows="2">{{ settings.popunder_script }}</textarea>

                    <label>Gateway Timer Seconds:</label>
                    <input type="number" name="gateway_timer_sec" value="{{ settings.gateway_timer_sec or 5 }}" style="width:100px;">

                    <label>Telegram Channel Link:</label>
                    <input type="text" name="tg_link" value="{{ settings.tg_link }}">

                    <label>Announcement Bar Text:</label>
                    <input type="text" name="announcement" value="{{ settings.announcement }}">

                    <button type="submit" class="btn btn-red" style="margin-top:10px; width:100%; padding:12px;">💾 Save Settings</button>
                </div>
            </form>
        </div>

        <!-- 5. CONTENT MANAGER -->
        <div id="content" class="tab-content">
            <h3>Manage Posts & Episodes</h3>
            {% for p in posts %}
            <div style="padding:10px; background:rgba(30,41,59,0.5); border-radius:8px; margin-bottom:8px; display:flex; justify-content:space-between; align-items:center;">
                <div>
                    <strong>{{ p.title }}</strong> <small style="color:#ff2a5f;">[{{ p.category }}]</small>
                </div>
                <div>
                    <a href="/admin/episodes/{{ p.id }}" class="btn btn-blue" style="padding:4px 8px;">📺 Episodes</a>
                    <a href="/edit/{{ p.id }}" class="btn btn-dark" style="padding:4px 8px;">Edit</a>
                    <a href="/delete/{{ p.id }}" class="btn btn-red" style="padding:4px 8px;" onclick="return confirm('Delete?')">Delete</a>
                </div>
            </div>
            {% endfor %}
        </div>
    </div>

    <script>
        function switchTab(tabId) {
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            event.target.classList.add('active');
            document.getElementById(tabId).classList.add('active');
        }

        new Chart(document.getElementById('viewsChart'), {
            type: 'line',
            data: {
                labels: {{ diag.dates_labels | safe }},
                datasets: [{
                    label: 'Views',
                    data: {{ diag.views_series | safe }},
                    borderColor: '#ff2a5f',
                    backgroundColor: 'rgba(255, 42, 95, 0.1)',
                    fill: true, tension: 0.4
                }]
            },
            options: { responsive: true, plugins: { legend: { display: false } } }
        });

        new Chart(document.getElementById('sourceChart'), {
            type: 'doughnut',
            data: {
                labels: {{ diag.source_labels | safe }},
                datasets: [{
                    data: {{ diag.source_counts | safe }},
                    backgroundColor: ['#38bdf8', '#0088cc', '#10b981', '#64748b']
                }]
            },
            options: { responsive: true }
        });
    </script>
</body></html>
"""
# CineStream Pro Studio - Part 5/6
# (Input Form Template & Live Auto-Fill Autocomplete Engine)

FORM_HTML = """
<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>{{ action_title }}</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
<style>
    body { background:#090d16; color:#f1f5f9; font-family:sans-serif; padding:12px; max-width:700px; margin:auto; font-size:14px; }
    .form-container { background:rgba(15, 23, 42, 0.85); padding:15px; border-radius:10px; border:1px solid rgba(255,255,255,0.05); }
    label { font-weight:bold; color:#38bdf8; display:block; margin-top:10px; margin-bottom:3px;}
    input[type="text"], select, textarea { width:100%; padding:8px; border-radius:6px; border:1px solid rgba(255,255,255,0.1); background:rgba(30,41,59,0.6); color:#fff; box-sizing:border-box; }
    .btn-submit { padding:12px; width:100%; background:#ff2a5f; color:white; border:none; border-radius:6px; cursor:pointer; font-weight:bold; margin-top:15px; }
    
    .tmdb-autocomplete { position:relative; }
    .tmdb-results { position:absolute; top:100%; left:0; right:0; background:#0f172a; border:1px solid #10b981; border-radius:8px; max-height:220px; overflow-y:auto; z-index:999; display:none; }
    .tmdb-item { display:flex; align-items:center; gap:10px; padding:8px; border-bottom:1px solid rgba(255,255,255,0.05); cursor:pointer; }
    .tmdb-item:hover { background:rgba(16, 185, 129, 0.2); }
    .tmdb-item img { width:32px; height:48px; object-fit:cover; border-radius:4px; }
</style></head>
<body>
    <h2 style="color:#ff2a5f;">{{ action_title }}</h2>

    <!-- SMART TMDB LIVE SEARCH & AUTO-EMBED GENERATOR WIDGET -->
    <div style="background:rgba(16, 185, 129, 0.1); border:1px solid #10b981; padding:12px; border-radius:10px; margin-bottom:15px;" class="tmdb-autocomplete">
        <h3 style="color:#10b981; margin:0 0 8px 0;"><i class="fa-solid fa-wand-magic-sparkles"></i> Smart Auto Embed & Fetcher</h3>
        <div style="display:flex; gap:8px;">
            <input type="text" id="tmdb_id_input" placeholder="Type Movie/Anime Name or ID..." onkeyup="tmdbLiveSuggest()" autocomplete="off">
            <select id="tmdb_type" style="width:110px;">
                <option value="movie">Movie</option>
                <option value="tv">TV / Anime</option>
            </select>
        </div>
        <div id="tmdb_suggestions" class="tmdb-results"></div>
    </div>

    <div class="form-container">
        <form method="post">
            <input type="hidden" id="tmdb_id" name="tmdb_id" value="{{ post.tmdb_id if post else '' }}">
            
            <label>Title:</label> <input type="text" id="title" name="title" value="{{ post.title if post else '' }}" required>
            <label>Category:</label>
            <select id="category" name="category">
                <option {% if post and post.category == "Hindi Anime" %}selected{% endif %}>Hindi Anime</option>
                <option {% if post and post.category == "Hindi Movies" %}selected{% endif %}>Hindi Movies</option>
                <option {% if post and post.category == "Web Series" %}selected{% endif %}>Web Series</option>
                <option {% if post and post.category == "Korean Drama" %}selected{% endif %}>Korean Drama</option>
            </select>
            
            <div style="display:flex; gap:10px;">
                <div style="flex:1;"><label>IMDb Rating:</label> <input type="text" id="imdb_rating" name="imdb_rating" value="{{ post.imdb_rating if post else '8.5' }}"></div>
                <div style="flex:1;"><label>Release Year:</label> <input type="text" id="release_year" name="release_year" value="{{ post.release_year if post else '' }}"></div>
            </div>

            <label>Poster Image URL:</label> 
            <input type="text" id="poster_url" name="poster_url" value="{{ post.poster if post else '' }}">
            
            <label style="color:#10b981;">🖼️ Description Manual Banner / Screenshot Image URL (Optional):</label> 
            <input type="text" id="banner_img" name="banner_img" value="{{ post.banner_img if post else '' }}">

            <label>Rich Details & Specs (Story-telling style):</label> 
            <textarea id="details" name="details" rows="8">{{ post.details if post else '' }}</textarea>
            
            <label style="color:#38bdf8;">▶ Auto Generated Streaming Link (Watch Online):</label> 
            <input type="text" id="watch_link" name="watch_link" value="{{ post.watch_link if post else '#' }}">
            
            <label style="color:#10b981;">⬇ Auto Generated Download Link:</label> 
            <input type="text" id="download_link" name="download_link" value="{{ post.download_link if post else '' }}">
            
            <div style="background:rgba(245, 158, 11, 0.1); padding:12px; border-radius:8px; margin-top:15px;">
                <h3 style="color:#f59e0b; margin:0;">🤖 vidIQ Catchy AI SEO Engine</h3>
                <button type="button" onclick="generateSEO()" style="background:#10b981; color:white; border:none; padding:8px; border-radius:6px; cursor:pointer; font-weight:bold; margin-top:8px; width:100%;">⚡ Auto-Generate Catchy SEO & Social Hooks</button>
                <label>SEO Title:</label> <input type="text" id="seo_title" name="seo_title" value="{{ post.seo_title if post else '' }}">
                <label>Meta Description:</label> <input type="text" id="seo_desc" name="seo_desc" value="{{ post.seo_desc if post else '' }}">
                <label>Catchy Keywords & Hashtags:</label> <input type="text" id="seo_keywords" name="seo_keywords" value="{{ post.seo_keywords if post else '' }}">
            </div>
            
            <button type="submit" class="btn-submit">💾 Save Post</button>
        </form>
    </div>

    <script>
        let tmdbTimer;
        function tmdbLiveSuggest() {
            clearTimeout(tmdbTimer);
            let query = document.getElementById('tmdb_id_input').value.trim();
            let type = document.getElementById('tmdb_type').value;
            let box = document.getElementById('tmdb_suggestions');

            if(query.length < 2) { box.style.display = 'none'; return; }

            tmdbTimer = setTimeout(() => {
                fetch(`/api/tmdb_live_search?q=${encodeURIComponent(query)}&type=${type}`)
                .then(r => r.json())
                .then(data => {
                    box.innerHTML = '';
                    if(data.length > 0) {
                        data.forEach(item => {
                            box.innerHTML += `
                                <div class="tmdb-item" onclick="selectTMDB('${item.id}', '${type}')">
                                    <img src="${item.poster}">
                                    <div>
                                        <strong>${item.title}</strong>
                                        <small style="color:#38bdf8; display:block;">Year: ${item.year || 'N/A'}</small>
                                    </div>
                                </div>`;
                        });
                        box.style.display = 'block';
                    } else { box.style.display = 'none'; }
                });
            }, 300);
        }

        function selectTMDB(id, type) {
            document.getElementById('tmdb_suggestions').style.display = 'none';
            document.getElementById('tmdb_id_input').value = id;
            
            fetch(`/api/tmdb_fetch?id=${id}&type=${type}`)
            .then(res => res.json())
            .then(data => {
                if(data.error) { alert("Fetch failed!"); return; }
                document.getElementById('tmdb_id').value = id;
                document.getElementById('title').value = data.title;
                document.getElementById('poster_url').value = data.poster;
                document.getElementById('banner_img').value = data.banner_img;
                document.getElementById('imdb_rating').value = data.imdb_rating;
                document.getElementById('release_year').value = data.release_year;
                document.getElementById('details').value = data.details;
                document.getElementById('watch_link').value = data.watch_link;
                document.getElementById('download_link').value = data.download_link;
                document.getElementById('seo_title').value = data.seo_title;
                document.getElementById('seo_desc').value = data.seo_desc;
                document.getElementById('seo_keywords').value = data.seo_keywords;
            });
        }

        function generateSEO() {
            const title = document.getElementById('title').value, category = document.getElementById('category').value;
            if(!title) { alert("Enter Title first!"); return; }
            fetch('/api/generate_advanced_seo', { method: 'POST', headers: {'Content-Type': 'application/x-www-form-urlencoded'}, body: `title=${encodeURIComponent(title)}&category=${encodeURIComponent(category)}` }).then(res => res.json()).then(data => {
                document.getElementById('seo_title').value = data.seo_title;
                document.getElementById('seo_desc').value = data.seo_desc;
                document.getElementById('seo_keywords').value = data.seo_keywords;
            });
        }
    </script>
</body></html>
"""

EPISODES_ADMIN_HTML = """
<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>Manage Episodes</title>
<style>
    body { background:#090d16; color:#f1f5f9; font-family:sans-serif; padding: 12px; max-width: 600px; margin: auto; }
    .box { background:rgba(15, 23, 42, 0.8); padding:15px; border-radius:10px; margin-bottom:15px; }
    input[type="text"], input[type="number"] { width:100%; padding:8px; border-radius:6px; border:1px solid rgba(255,255,255,0.1); background:rgba(30,41,59,0.6); color:#fff; box-sizing:border-box; margin-bottom:8px; }
    .btn { padding:10px; width:100%; background:#ff2a5f; color:white; border:none; border-radius:6px; cursor:pointer; font-weight:bold; }
</style></head>
<body>
    <h2 style="color:#ff2a5f;">📺 Episodes for "{{ post.title }}"</h2>
    <div class="box">
        <h3>➕ Add Episode</h3>
        <form action="/admin/add_episode/{{ post.id }}" method="post">
            <input type="number" name="episode_num" placeholder="Ep Number (e.g. 1)">
            <input type="text" name="title" placeholder="Ep Title (e.g. Episode 1)" required>
            <input type="text" name="watch_link" placeholder="Watch Link (https://...)">
            <input type="text" name="download_link" placeholder="Download Link (https://...)">
            <button type="submit" class="btn"> Save Episode</button>
        </form>
    </div>
    <div class="box">
        <h3>📋 Existing Episodes</h3>
        {% for ep in episodes %}
        <div style="display:flex; justify-content:space-between; padding:8px 0; border-bottom:1px solid rgba(255,255,255,0.05);">
            <span>Ep {{ ep[2] }}: {{ ep[3] }}</span>
            <a href="/admin/delete_episode/{{ ep[0] }}/{{ post.id }}" style="color:#ff2a5f; font-weight:bold;">❌ Delete</a>
        </div>
        {% endfor %}
    </div>
    <a href="/dashboard" style="color:#38bdf8;">← Back to Dashboard</a>
</body></html>
"""
# CineStream Pro Studio - Part 6/6
# (Complete Flask Logic & Route Dispatcher)

def render_ext(template_string, **context):
    context['settings'] = get_settings_dict()
    context['base.html'] = BASE_HTML
    env = app.jinja_env
    if 'base.html' not in env.cache:
        app.jinja_loader = DictLoader({'base.html': BASE_HTML})
    return render_template_string(template_string, **context)

@app.route('/')
def home():
    log_visitor_traffic(request)
    category = request.args.get('category')
    conn = sqlite3.connect('cineverse.db')
    cursor = conn.cursor()
    if category: cursor.execute("SELECT * FROM posts WHERE category = ? ORDER BY id DESC", (category,))
    else: cursor.execute("SELECT * FROM posts ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()
    posts = [row_to_post(r) for r in rows]
    return render_ext(HOME_HTML, posts=posts)

@app.route('/post/<int:id>')
def single_post(id):
    log_visitor_traffic(request)
    conn = sqlite3.connect('cineverse.db')
    cursor = conn.cursor()
    cursor.execute("UPDATE posts SET views = views + 1 WHERE id = ?", (id,))
    conn.commit()
    cursor.execute("SELECT * FROM posts WHERE id = ?", (id,))
    raw_post = cursor.fetchone()
    cursor.execute("SELECT * FROM episodes WHERE post_id = ? ORDER BY episode_num ASC, id ASC", (id,))
    episodes = cursor.fetchall()
    conn.close()
    if not raw_post: return "Post not found!", 404
    p = row_to_post(raw_post)
    formatted_details = format_details_to_html(p['details'], banner_url=p.get('banner_img'), default_poster=p.get('poster'))
    return render_ext(POST_HTML, p=p, formatted_details=formatted_details, episodes=episodes)

@app.route('/track/<int:id>/<type>')
def track_link(id, type):
    conn = sqlite3.connect('cineverse.db')
    cursor = conn.cursor()
    cursor.execute("UPDATE posts SET clicks = clicks + 1 WHERE id = ?", (id,))
    conn.commit()
    cursor.execute("SELECT watch_link, download_link FROM posts WHERE id = ?", (id,))
    links = cursor.fetchone()
    conn.close()
    if not links: return "Link not found!", 404
    
    s = get_settings_dict()
    target_url = links[0] if type == 'watch' else links[1]
    if type == 'download' and (not target_url or target_url == '#' or target_url.strip() == ''):
        target_url = s.get('global_download_link') or '#'

    target_url = shorten_destination_url(target_url)

    if s.get('dmca_shield_enabled'):
        target_url = decode_safe_link(encode_safe_link(target_url))

    if s.get('link_gateway_enabled'):
        return render_ext(GATEWAY_HTML, target_url=target_url)
    
    return redirect(target_url or '#')

@app.route('/api/search')
def api_search():
    q = request.args.get('q', '')
    if q: log_visitor_traffic(request, search_q=q)
    conn = sqlite3.connect('cineverse.db')
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, poster FROM posts WHERE title LIKE ? LIMIT 5", ('%'+q+'%',))
    rows = cursor.fetchall()
    conn.close()
    return jsonify([{"id": r[0], "title": r[1], "poster": r[2]} for r in rows])

@app.route('/api/tmdb_live_search')
def api_tmdb_live_search():
    q = request.args.get('q', '').strip()
    media_type = request.args.get('type', 'movie')
    if not q: return jsonify([])
    results = tmdb_live_search_query(q, media_type=media_type)
    return jsonify(results)

@app.route('/api/tmdb_fetch')
def api_tmdb_fetch():
    tmdb_id = request.args.get('id', '').strip()
    media_type = request.args.get('type', 'movie')
    if not tmdb_id: return jsonify({"error": "No ID provided"}), 400
    data = tmdb_smart_fetch_details(tmdb_id, media_type=media_type)
    return jsonify(data) if data else (jsonify({"error": "Fetch failed"}), 404)

@app.route('/api/generate_advanced_seo', methods=['POST'])
def generate_advanced_seo():
    title = request.form.get('title', '').strip()
    category = request.form.get('category', 'Hindi Movies')
    year = datetime.now().year
    seo_title = f"{title} ({year}) Full Movie Download HD 1080p 720p [Hindi Dubbed]"
    seo_desc = f"Watch & Download {title} in HD 1080p/720p. Direct high-speed link on CineStream Pro."
    tag_clean = title.replace(" ", "").lower()
    seo_keywords = f"{title}, {title} download, {title} hindi dubbed, #{tag_clean}, #cinestream"
    return jsonify({"seo_title": seo_title, "seo_desc": seo_desc, "seo_keywords": seo_keywords})

@app.route('/admin/import_tmdb/<type>')
def admin_import_tmdb(type):
    if not session.get('logged_in'): return redirect(url_for('admin_login'))
    url = f"https://api.themoviedb.org/3/movie/popular?api_key={TMDB_API_KEY}&language=en-US&page=1"
    cat_name = "Hindi Movies"
    if type == "trending_anime":
        url = f"https://api.themoviedb.org/3/discover/tv?api_key={TMDB_API_KEY}&with_keywords=210024&language=en-US&page=1"
        cat_name = "Hindi Anime"
    elif type == "web_series":
        url = f"https://api.themoviedb.org/3/tv/popular?api_key={TMDB_API_KEY}&language=en-US&page=1"
        cat_name = "Web Series"
        
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=8) as response:
            data = json.loads(response.read().decode('utf-8'))
            results = data.get('results', [])[:10]
            conn = sqlite3.connect('cineverse.db')
            cursor = conn.cursor()
            for item in results:
                title = item.get('title') or item.get('name')
                poster_path = item.get('poster_path')
                poster = f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else ""
                details_text = f"• Title: {title}\n• Category: {cat_name}\n\nStoryline: {item.get('overview', '')}"
                cursor.execute("SELECT id FROM posts WHERE title = ?", (title,))
                if not cursor.fetchone():
                    cursor.execute("INSERT INTO posts (title, category, poster, details, watch_link, download_link) VALUES (?, ?, ?, ?, ?, ?)", (title, cat_name, poster, details_text, "#", ""))
                    last_id = cursor.lastrowid
                    send_telegram_broadcast(title, cat_name, last_id, poster)
            conn.commit()
            conn.close()
    except Exception: pass
    return redirect(url_for('dashboard'))

@app.route('/update_monetization_settings', methods=['POST'])
def update_monetization_settings():
    if not session.get('logged_in'): return redirect(url_for('admin_login'))
    conn = sqlite3.connect('cineverse.db')
    cursor = conn.cursor()
    cursor.execute(
        """UPDATE settings SET 
            direct_ad_link=?, global_download_link=?, ad_script=?, popunder_script=?, 
            link_gateway_enabled=?, adblock_detector_enabled=?, fake_player_ad_enabled=?, gateway_timer_sec=?, 
            tg_link=?, announcement=?, tg_bot_token=?, tg_channel_id=?, auto_tg_post_enabled=?, dmca_shield_enabled=?,
            shortener_api_url=?, shortener_api_key=?, shortener_enabled=?
            WHERE id=1""",
        (
            request.form.get('direct_ad_link'), request.form.get('global_download_link'), request.form.get('ad_script'), request.form.get('popunder_script'),
            int(request.form.get('link_gateway_enabled', 1)), int(request.form.get('adblock_detector_enabled', 1)),
            int(request.form.get('fake_player_ad_enabled', 1)), int(request.form.get('gateway_timer_sec', 5)),
            request.form.get('tg_link'), request.form.get('announcement'),
            request.form.get('tg_bot_token'), request.form.get('tg_channel_id'),
            int(request.form.get('auto_tg_post_enabled', 1)), int(request.form.get('dmca_shield_enabled', 1)),
            request.form.get('shortener_api_url'), request.form.get('shortener_api_key'),
            int(request.form.get('shortener_enabled', 0))
        )
    )
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard'))

@app.route('/add', methods=['GET', 'POST'])
def add_post():
    if not session.get('logged_in'): return redirect(url_for('admin_login'))
    if request.method == 'POST':
        t, c, p, b, d, wl, dl, st, sd, sk, tmdb_id, rating, year = [request.form.get(k) for k in ('title','category','poster_url','banner_img','details','watch_link','download_link','seo_title','seo_desc','seo_keywords','tmdb_id','imdb_rating','release_year')]
        conn = sqlite3.connect('cineverse.db')
        cursor = conn.cursor()
        cursor.execute("INSERT INTO posts (title, category, poster, banner_img, details, watch_link, download_link, seo_title, seo_desc, seo_keywords, tmdb_id, imdb_rating, release_year) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (t, c, p, b, d, wl, dl, st, sd, sk, tmdb_id, rating, year))
        last_id = cursor.lastrowid
        conn.commit()
        conn.close()
        send_telegram_broadcast(t, c, last_id, p)
        return redirect(url_for('dashboard'))
    return render_template_string(FORM_HTML, action_title="Create New Post", post=None)

@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit_post(id):
    if not session.get('logged_in'): return redirect(url_for('admin_login'))
    conn = sqlite3.connect('cineverse.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM posts WHERE id = ?", (id,))
    raw_post = cursor.fetchone()
    post = row_to_post(raw_post)
    if request.method == 'POST':
        t, c, p, b, d, wl, dl, st, sd, sk, tmdb_id, rating, year = [request.form.get(k) for k in ('title','category','poster_url','banner_img','details','watch_link','download_link','seo_title','seo_desc','seo_keywords','tmdb_id','imdb_rating','release_year')]
        cursor.execute("UPDATE posts SET title=?, category=?, poster=?, banner_img=?, details=?, watch_link=?, download_link=?, seo_title=?, seo_desc=?, seo_keywords=?, tmdb_id=?, imdb_rating=?, release_year=? WHERE id=?", (t, c, p, b, d, wl, dl, st, sd, sk, tmdb_id, rating, year, id))
        conn.commit()
        conn.close()
        return redirect(url_for('dashboard'))
    conn.close()
    return render_template_string(FORM_HTML, action_title="Edit Post", post=post)

@app.route('/delete/<int:id>')
def delete_post(id):
    if not session.get('logged_in'): return redirect(url_for('admin_login'))
    conn = sqlite3.connect('cineverse.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM posts WHERE id = ?", (id,))
    post = row_to_post(cursor.fetchone())
    cursor.execute("DELETE FROM posts WHERE id = ?", (id,))
    cursor.execute("DELETE FROM episodes WHERE post_id = ?", (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard'))

@app.route('/admin/episodes/<int:post_id>')
def admin_episodes(post_id):
    if not session.get('logged_in'): return redirect(url_for('admin_login'))
    conn = sqlite3.connect('cineverse.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM posts WHERE id = ?", (post_id,))
    raw_post = cursor.fetchone()
    post = row_to_post(raw_post)
    cursor.execute("SELECT * FROM episodes WHERE post_id = ? ORDER BY episode_num ASC", (post_id,))
    episodes = cursor.fetchall()
    conn.close()
    return render_template_string(EPISODES_ADMIN_HTML, post=post, episodes=episodes)

@app.route('/admin/add_episode/<int:post_id>', methods=['POST'])
def add_episode(post_id):
    if not session.get('logged_in'): return redirect(url_for('admin_login'))
    ep_num, title, wl, dl = request.form.get('episode_num'), request.form.get('title'), request.form.get('watch_link'), request.form.get('download_link')
    conn = sqlite3.connect('cineverse.db')
    cursor = conn.cursor()
    cursor.execute("INSERT INTO episodes (post_id, episode_num, title, watch_link, download_link) VALUES (?, ?, ?, ?, ?)", (post_id, ep_num or None, title, wl, dl))
    conn.commit()
    conn.close()
    return redirect(f"/admin/episodes/{post_id}")

@app.route('/admin/delete_episode/<int:ep_id>/<int:post_id>')
def delete_episode(ep_id, post_id):
    if not session.get('logged_in'): return redirect(url_for('admin_login'))
    conn = sqlite3.connect('cineverse.db')
    cursor = conn.cursor()
    cursor.execute("DELETE FROM episodes WHERE id = ?", (ep_id,))
    conn.commit()
    conn.close()
    return redirect(f"/admin/episodes/{post_id}")

@app.route('/admin', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        if request.form.get('admin_key') == "nishit":
            session['logged_in'] = True
            return redirect(url_for('dashboard'))
    LOGIN = """<!DOCTYPE html><html><body style="background:#090d16; color:#fff; text-align:center; padding:50px;"><form method="post"><input type="password" name="admin_key" placeholder="Admin Key" style="padding:10px;"><button type="submit">Login</button></form></body></html>"""
    return render_template_string(LOGIN)

@app.route('/dashboard')
def dashboard():
    if not session.get('logged_in'): return redirect(url_for('admin_login'))
    time_filter = request.args.get('filter', '28_days')
    conn = sqlite3.connect('cineverse.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM posts ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()
    posts = [row_to_post(r) for r in rows]
    diag = calculate_studio_meta_analytics(time_filter=time_filter)
    return render_template_string(ADMIN_HTML, posts=posts, diag=diag, settings=get_settings_dict())

@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    return redirect(url_for('admin_login'))

if __name__ == '__main__':
    app.run(host="0.0.0.0", port=8080, debug=False)
