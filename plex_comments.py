"""
Plex Comments Plugin
====================
A Streamlit app that adds a YouTube-style comment system to your Plex library.
Users can browse videos, post comments, reply, like, and delete their own comments.

Run with:
    streamlit run plex_comments.py
"""

import streamlit as st
from datetime import datetime
import comments_db

# ---------------------------------------------------------------------------
# Page config (must be first Streamlit call)
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Plex Comments",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Init DB
# ---------------------------------------------------------------------------
comments_db.init_db()

# ---------------------------------------------------------------------------
# CSS — Plex-inspired dark theme
# ---------------------------------------------------------------------------
st.markdown("""
<style>
/* ---- global ---- */
[data-testid="stAppViewContainer"] { background: #111; }
[data-testid="stSidebar"]          { background: #1a1a1a; }
section.main > div                 { padding-top: 1rem; }

/* ---- comment cards ---- */
.cm-block {
    padding: 10px 0 6px 0;
    border-bottom: 1px solid #2a2a2a;
}
.cm-block-reply {
    padding: 8px 0 4px 0;
    margin-left: 44px;
    border-bottom: 1px solid #222;
}
.cm-author {
    color: #e5a00d;
    font-weight: 700;
    font-size: 0.88rem;
}
.cm-author-reply {
    color: #b87800;
    font-weight: 600;
    font-size: 0.85rem;
}
.cm-time {
    color: #666;
    font-size: 0.78rem;
    margin-left: 8px;
}
.cm-body {
    color: #ccc;
    font-size: 0.92rem;
    margin: 5px 0 4px 0;
    line-height: 1.55;
    white-space: pre-wrap;
}

/* ---- action buttons ---- */
div[data-testid="stHorizontalBlock"] button[kind="secondary"] {
    background: transparent !important;
    border: none !important;
    color: #666 !important;
    padding: 2px 6px !important;
    font-size: 0.78rem !important;
    min-height: 0 !important;
    height: 24px !important;
}
div[data-testid="stHorizontalBlock"] button[kind="secondary"]:hover {
    color: #e5a00d !important;
    background: rgba(229,160,13,0.08) !important;
}

/* ---- video list buttons ---- */
.stButton > button {
    text-align: left !important;
    justify-content: flex-start !important;
}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def fmt_time(ts: str) -> str:
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f"):
        try:
            return datetime.strptime(ts, fmt).strftime("%b %d, %Y  %H:%M")
        except ValueError:
            pass
    return ts


def connect_plex(url: str, token: str):
    """Return a PlexServer or raise on failure."""
    from plexapi.server import PlexServer
    return PlexServer(url.rstrip("/"), token)


# ---------------------------------------------------------------------------
# Comment renderer
# ---------------------------------------------------------------------------

def render_comment(comment: dict, replies: dict, liked_ids: set,
                   video_id: str, video_title: str, current_user: str,
                   depth: int = 0) -> None:
    """Render one comment (and its replies if depth==0)."""
    cid = comment["id"]
    is_own = bool(current_user) and comment["username"] == current_user
    is_liked = cid in liked_ids
    prefix = f"d{depth}c{cid}"

    # --- card HTML ---
    block_class = "cm-block-reply" if depth > 0 else "cm-block"
    author_class = "cm-author-reply" if depth > 0 else "cm-author"

    st.markdown(
        f'<div class="{block_class}">'
        f'<span class="{author_class}">@{comment["username"]}</span>'
        f'<span class="cm-time">{fmt_time(comment["created_at"])}</span>'
        f'<div class="cm-body">{comment["content"]}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # --- action row ---
    btn_cols = st.columns([0.9, 0.75, 0.75, 0.75, 8])

    with btn_cols[0]:
        heart = "❤️" if is_liked else "🤍"
        label = f"{heart} {comment['likes']}"
        if st.button(label, key=f"like_{prefix}", help="Like / Unlike"):
            if not current_user:
                st.toast("Set a display name in the sidebar first.", icon="⚠️")
            else:
                comments_db.toggle_like(cid, current_user)
                st.rerun()

    with btn_cols[1]:
        if current_user and depth == 0:
            reply_visible = st.session_state.get(f"show_reply_{cid}", False)
            reply_icon = "▲ Reply" if reply_visible else "↩ Reply"
            if st.button(reply_icon, key=f"replybtn_{prefix}"):
                st.session_state[f"show_reply_{cid}"] = not reply_visible
                st.rerun()

    with btn_cols[2]:
        if is_own:
            if st.button("🗑 Delete", key=f"del_{prefix}"):
                comments_db.delete_comment(cid, current_user)
                # Clean up any open reply state
                st.session_state.pop(f"show_reply_{cid}", None)
                st.session_state.pop(f"show_replies_{cid}", None)
                st.rerun()

    # --- inline reply form ---
    if depth == 0 and st.session_state.get(f"show_reply_{cid}"):
        with st.container():
            st.markdown(
                '<div style="margin-left:44px;margin-top:4px;">',
                unsafe_allow_html=True,
            )
            with st.form(key=f"reply_form_{cid}", clear_on_submit=True):
                reply_text = st.text_area(
                    f"Reply to @{comment['username']}",
                    placeholder="Write a reply…",
                    height=68,
                )
                c1, c2, _ = st.columns([1, 1, 6])
                with c1:
                    if st.form_submit_button("Post Reply", type="primary"):
                        if reply_text.strip():
                            comments_db.add_comment(
                                video_id, video_title,
                                current_user, reply_text.strip(),
                                parent_id=cid,
                            )
                            st.session_state[f"show_reply_{cid}"] = False
                            st.rerun()
                        else:
                            st.error("Reply cannot be empty.")
                with c2:
                    if st.form_submit_button("Cancel"):
                        st.session_state[f"show_reply_{cid}"] = False
                        st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

    # --- threaded replies (depth-0 only) ---
    if depth == 0 and cid in replies:
        thread = replies[cid]
        count = len(thread)
        show_key = f"show_replies_{cid}"
        visible = st.session_state.get(show_key, True)

        toggle_label = (
            f"▲ Hide {count} {'reply' if count == 1 else 'replies'}"
            if visible
            else f"▼ {count} {'reply' if count == 1 else 'replies'}"
        )
        col_toggle, _ = st.columns([1.4, 8])
        with col_toggle:
            if st.button(toggle_label, key=f"togglereply_{cid}"):
                st.session_state[show_key] = not visible
                st.rerun()

        if visible:
            for reply in thread:
                render_comment(
                    reply, {}, liked_ids, video_id, video_title, current_user, depth=1
                )


# ===========================================================================
# SIDEBAR
# ===========================================================================
with st.sidebar:
    st.markdown("## 🎬 Plex Comments")
    st.markdown("---")

    # ---- Connection ----
    st.markdown("### Server")
    plex_url = st.text_input(
        "URL",
        value=st.session_state.get("plex_url", "http://localhost:32400"),
        placeholder="http://192.168.1.x:32400",
    )
    plex_token = st.text_input(
        "X-Plex-Token",
        value=st.session_state.get("plex_token", ""),
        type="password",
        placeholder="Your Plex token",
        help=(
            "Open Plex Web → any media item → ··· → Get Info → View XML. "
            "Copy X-Plex-Token from the URL."
        ),
    )

    connect_clicked = st.button("Connect", use_container_width=True, type="primary")

    if connect_clicked:
        if not plex_url or not plex_token:
            st.error("Both URL and token are required.")
        else:
            with st.spinner("Connecting…"):
                try:
                    srv = connect_plex(plex_url, plex_token)
                    st.session_state.update(
                        plex_url=plex_url,
                        plex_token=plex_token,
                        plex_connected=True,
                        plex_server_name=srv.friendlyName,
                        plex_version=srv.version,
                    )
                    st.success(f"Connected to **{srv.friendlyName}**")
                except Exception as exc:
                    st.error(f"Connection failed: {exc}")
                    st.session_state["plex_connected"] = False

    if st.session_state.get("plex_connected"):
        st.caption(f"✅ {st.session_state.get('plex_server_name', 'Unknown')}")
        if st.button("Disconnect", use_container_width=True):
            for k in ("plex_connected", "plex_url", "plex_token",
                      "plex_server_name", "plex_version",
                      "selected_video_id", "selected_video_title"):
                st.session_state.pop(k, None)
            st.rerun()

    st.markdown("---")

    # ---- User profile ----
    st.markdown("### Your Profile")
    name_input = st.text_input(
        "Display name",
        value=st.session_state.get("username", ""),
        placeholder="Choose a name",
    )
    if name_input != st.session_state.get("username", ""):
        st.session_state["username"] = name_input

    if st.session_state.get("username"):
        st.caption(f"Posting as **{st.session_state['username']}**")
    else:
        st.caption("Set a name to post comments.")

    st.markdown("---")
    st.caption("Comments stored locally · SQLite")


# ===========================================================================
# MAIN — landing page when not connected
# ===========================================================================
if not st.session_state.get("plex_connected"):
    st.title("🎬 Plex Comments")
    st.markdown("""
Welcome! Connect your Plex server in the sidebar to add YouTube-style comments
to your media library.

**Features**
- Post comments on any movie or TV episode
- Reply to comments (one level deep, like YouTube)
- Like / unlike comments
- Delete your own comments
- Sort by Newest, Oldest, or Most Liked
- Search your library

**How to find your Plex token**
1. Open Plex Web and navigate to any media item
2. Click `···` → **Get Info** → **View XML**
3. Copy the `X-Plex-Token` value from the address bar

Comments are stored in a local SQLite file (`plex_comments.db`) so they
persist across sessions.
    """)
    st.stop()


# ===========================================================================
# MAIN — connected view
# ===========================================================================
try:
    plex = connect_plex(st.session_state["plex_url"], st.session_state["plex_token"])
except Exception as e:
    st.error(f"Lost connection to Plex: {e}")
    st.session_state["plex_connected"] = False
    st.stop()

st.title("🎬 Plex Comments")

col_browser, col_main = st.columns([1, 2.5], gap="large")

# ---------------------------------------------------------------------------
# LEFT — library browser
# ---------------------------------------------------------------------------
with col_browser:
    st.subheader("Library")

    try:
        all_sections = plex.library.sections()
    except Exception as e:
        st.error(f"Could not load library: {e}")
        st.stop()

    video_sections = [s for s in all_sections if s.type in ("movie", "show")]
    if not video_sections:
        st.warning("No video libraries found on this server.")
        st.stop()

    section_icons = {"movie": "🎬", "show": "📺"}
    selected_section = st.selectbox(
        "Section",
        video_sections,
        format_func=lambda s: f"{section_icons.get(s.type, '▶')} {s.title}",
    )

    search = st.text_input("Search", placeholder="Filter titles…")

    sort_label = st.selectbox(
        "Sort",
        ["Recently Added", "Title A–Z", "Year"],
        label_visibility="collapsed",
    )
    sort_map = {
        "Title A–Z":      "titleSort",
        "Recently Added": "addedAt:desc",
        "Year":           "year:desc",
    }

    with st.spinner("Loading…"):
        try:
            if search:
                items = selected_section.search(title=search)
            else:
                items = selected_section.all(sort=sort_map.get(sort_label, "addedAt:desc"))
            items = items[:80]
        except Exception as e:
            st.error(f"Error: {e}")
            items = []

    if not items:
        st.info("No items found." if search else "Library is empty.")
    else:
        st.caption(f"Showing {len(items)} items")
        for item in items:
            year = getattr(item, "year", None)
            label = f"{item.title} ({year})" if year else item.title
            is_active = st.session_state.get("selected_video_id") == str(item.ratingKey)

            if st.button(
                label,
                key=f"item_{item.ratingKey}",
                use_container_width=True,
                type="primary" if is_active else "secondary",
            ):
                st.session_state.update(
                    selected_video_id=str(item.ratingKey),
                    selected_video_title=item.title,
                    selected_video_year=year,
                    selected_video_summary=getattr(item, "summary", ""),
                    selected_video_thumb=getattr(item, "thumb", None),
                )
                st.rerun()


# ---------------------------------------------------------------------------
# RIGHT — video details + comments
# ---------------------------------------------------------------------------
with col_main:
    if not st.session_state.get("selected_video_id"):
        st.info("Select a video from the library to view and post comments.")
        st.stop()

    video_id    = st.session_state["selected_video_id"]
    video_title = st.session_state["selected_video_title"]
    video_year  = st.session_state.get("selected_video_year")
    video_sum   = st.session_state.get("selected_video_summary", "")
    video_thumb = st.session_state.get("selected_video_thumb")
    current_user = st.session_state.get("username", "")

    # ---- Video header ----
    title_str = f"{video_title} ({video_year})" if video_year else video_title

    if video_thumb:
        thumb_url = (
            f"{st.session_state['plex_url']}{video_thumb}"
            f"?X-Plex-Token={st.session_state['plex_token']}"
        )
        t_col, i_col = st.columns([1, 4])
        with t_col:
            st.image(thumb_url, width=110)
        with i_col:
            st.markdown(f"### {title_str}")
            if video_sum:
                summary_short = video_sum[:280] + "…" if len(video_sum) > 280 else video_sum
                st.caption(summary_short)
    else:
        st.markdown(f"### {title_str}")
        if video_sum:
            st.caption(video_sum[:280] + "…" if len(video_sum) > 280 else video_sum)

    st.markdown("---")

    # ---- Load comments ----
    all_comments = comments_db.get_comments(video_id)
    top_level    = [c for c in all_comments if c["parent_id"] is None]
    replies_map: dict[int, list] = {}
    for c in all_comments:
        if c["parent_id"] is not None:
            replies_map.setdefault(c["parent_id"], []).append(c)

    # Sort replies oldest-first within each thread
    for pid in replies_map:
        replies_map[pid].sort(key=lambda c: c["created_at"])

    total = len(all_comments)
    st.subheader(f"💬 {total} Comment{'s' if total != 1 else ''}")

    # ---- New comment form ----
    if not current_user:
        st.warning("Set a display name in the sidebar to post comments.")
    else:
        with st.form("new_comment_form", clear_on_submit=True):
            st.markdown(f"**@{current_user}**")
            body = st.text_area(
                "Comment",
                placeholder=f"Share your thoughts on {video_title}…",
                height=88,
                label_visibility="collapsed",
            )
            submitted = st.form_submit_button("Post Comment", type="primary")
            if submitted:
                if body.strip():
                    comments_db.add_comment(video_id, video_title, current_user, body.strip())
                    st.rerun()
                else:
                    st.error("Comment cannot be empty.")

    # ---- Sort selector ----
    sort_col, _ = st.columns([2, 5])
    with sort_col:
        sort_by = st.selectbox(
            "Sort by",
            ["Newest First", "Oldest First", "Most Liked"],
            key="sort_comments",
        )

    if sort_by == "Newest First":
        top_level.sort(key=lambda c: c["created_at"], reverse=True)
    elif sort_by == "Oldest First":
        top_level.sort(key=lambda c: c["created_at"])
    else:
        top_level.sort(key=lambda c: c["likes"], reverse=True)

    st.markdown("---")

    # ---- Render comments ----
    if not top_level:
        st.info("No comments yet — be the first!")
    else:
        liked_ids = comments_db.get_liked_comment_ids(current_user)
        for comment in top_level:
            render_comment(
                comment, replies_map, liked_ids,
                video_id, video_title, current_user,
            )
