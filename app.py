import os
import requests
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

# Load local .env variables if present
load_dotenv()

# Page Configuration
st.set_page_config(
    page_title="LinkedIn AI Post Generator & Publisher",
    page_icon="🚀",
    layout="wide",
)

# Initialize Session State
if "generated_post" not in st.session_state:
    st.session_state.generated_post = ""
if "linkedin_urn" not in st.session_state:
    st.session_state.linkedin_urn = ""


def get_secret(key: str, default: str = "") -> str:
    """Safely fetch credentials from Streamlit secrets or environment variables."""
    try:
        if key in st.secrets:
            return st.secrets[key]
    except Exception:
        pass
    return os.getenv(key, default)


def get_linkedin_urn(access_token: str) -> tuple[bool, str]:
    """Fetch the authenticated user's LinkedIn Person URN via OpenID Connect userinfo."""
    url = "https://api.linkedin.com/v2/userinfo"
    headers = {"Authorization": f"Bearer {access_token.strip()}"}
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            data = response.json()
            sub = data.get("sub")
            if sub:
                return True, f"urn:li:person:{sub}"
            return False, "Could not find 'sub' ID in LinkedIn response."
        elif response.status_code == 401:
            return False, "Unauthorized (401): Your LinkedIn Access Token is invalid or expired."
        else:
            return False, f"Error {response.status_code}: {response.text}"
    except requests.RequestException as e:
        return False, f"Network error: {str(e)}"


def generate_linkedin_post(
    api_key: str,
    model: str,
    topic: str,
    audience: str,
    tone: str,
    length: str,
    include_hook: bool,
    include_hashtags: bool,
) -> str:
    """Generate a high-engagement LinkedIn post using the Groq API."""
    client = Groq(api_key=api_key.strip())

    system_prompt = (
        "You are an expert LinkedIn ghostwriter and personal branding strategist. "
        "Write high-converting, engaging LinkedIn posts tailored for human readers. "
        "Formatting rules:\n"
        "- Use generous whitespace and short, punchy paragraphs (1–2 sentences max).\n"
        "- Avoid generic corporate buzzwords, fluff, and robotic intros.\n"
        "- Use clean bullet points where helpful.\n"
        "- End with a natural, engaging Call-to-Action (CTA) that invites comments.\n"
        "- Output ONLY the post text ready for publishing—no introductory chatter or markdown code fences."
    )

    user_prompt = f"""
Create a LinkedIn post with the following parameters:
- **Topic / Core Idea:** {topic}
- **Target Audience:** {audience if audience else "General professionals"}
- **Tone / Style:** {tone}
- **Target Length:** {length}
- **Strong Scroll-Stopping Hook:** {"Yes, open with a bold, curiosity-driven first line." if include_hook else "Standard opening."}
- **Hashtags:** {"Include 3 to 5 relevant, niche hashtags at the very bottom." if include_hashtags else "Do NOT include any hashtags."}
"""

    chat_completion = client.chat.completions.create(
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        model=model,
        temperature=0.7,
        max_tokens=1024,
    )
    return chat_completion.choices[0].message.content.strip()


def publish_to_linkedin(access_token: str, author_urn: str, post_text: str) -> tuple[bool, str]:
    """Publish a text post to LinkedIn using the REST Posts API."""
    url = "https://api.linkedin.com/rest/posts"
    headers = {
        "Authorization": f"Bearer {access_token.strip()}",
        "Linkedin-Version": "202610",
        "X-Restli-Protocol-Version": "2.0.0",
        "Content-Type": "application/json",
    }
    payload = {
        "author": author_urn.strip(),
        "commentary": post_text,
        "visibility": "PUBLIC",
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": [],
        },
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=15)
        if response.status_code == 201:
            post_id = response.headers.get("x-restli-id", "Unknown ID")
            return True, f"Published successfully! (Post ID: {post_id})"
        elif response.status_code == 401:
            return False, "Unauthorized (401): Access token is invalid or expired."
        elif response.status_code == 403:
            return False, "Forbidden (403): Ensure your app has the 'w_member_social' permission enabled."
        else:
            return False, f"Failed ({response.status_code}): {response.text}"
    except requests.RequestException as e:
        return False, f"Network error: {str(e)}"


# --- SIDEBAR: Credentials & Configuration ---
with st.sidebar:
    st.header("⚙️ API Configuration")
    st.caption("Credentials load automatically from Streamlit Secrets or `.env`, or you can paste them below.")

    groq_api_key = st.text_input(
        "Groq API Key",
        value=get_secret("GROQ_API_KEY"),
        type="password",
        placeholder="gsk_...",
    )

    groq_model = st.selectbox(
        "Groq Model",
        options=[
            "llama-3.3-70b-versatile",
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
            "llama-3.1-8b-instant",
        ],
        index=0,
    )

    st.divider()

    linkedin_token = st.text_input(
        "LinkedIn Access Token",
        value=get_secret("LINKEDIN_ACCESS_TOKEN"),
        type="password",
        placeholder="AQV...",
    )

    # Pre-populate URN from secrets/env or session state
    default_urn = st.session_state.linkedin_urn or get_secret("LINKEDIN_AUTHOR_URN")
    linkedin_urn = st.text_input(
        "LinkedIn Author URN",
        value=default_urn,
        placeholder="urn:li:person:XXXXXXXX",
    )

    if st.button("🔍 Auto-Fetch My LinkedIn URN", use_container_width=True):
        if not linkedin_token:
            st.error("Please enter your LinkedIn Access Token first.")
        else:
            with st.spinner("Fetching profile URN..."):
                success, result = get_linkedin_urn(linkedin_token)
                if success:
                    st.session_state.linkedin_urn = result
                    st.success(f"Found: `{result}`")
                    st.rerun()
                else:
                    st.error(result)

    with st.expander("ℹ️ Quick Setup Help"):
        st.markdown(
            """
            1. **Groq Key:** Get a free key at [console.groq.com](https://console.groq.com).
            2. **LinkedIn App:** Create an app in the [LinkedIn Developer Portal](https://www.linkedin.com/developers/).
            3. Add **Share on LinkedIn** (`w_member_social`) and **Sign In with LinkedIn using OpenID Connect** (`openid`, `profile`) under *Products*.
            4. Generate an OAuth token via the *Auth -> OAuth 2.0 tools* tab.
            """
        )

# --- MAIN UI ---
st.title("🚀 LinkedIn AI Post Generator & Publisher")
st.markdown("Draft high-engagement LinkedIn posts with Groq and publish directly to your profile.")

col1, col2 = st.columns([1, 1], gap="large")

# LEFT COLUMN: Post Generator Inputs
with col1:
    st.subheader("1. Configure Your Post")

    topic = st.text_area(
        "Topic / Core Idea *",
        height=130,
        placeholder="e.g., 3 lessons I learned building an AI MVP in one weekend using Python and Streamlit...",
    )

    audience = st.text_input(
        "Target Audience",
        placeholder="e.g., Startup Founders, Software Engineers, Product Managers",
    )

    c1, c2 = st.columns(2)
    with c1:
        tone = st.selectbox(
            "Tone / Style",
            options=[
                "Professional & Insightful",
                "Storytelling / Personal",
                "Contrarian / Hot Take",
                "Educational / How-To",
                "Casual & Conversational",
            ],
        )
    with c2:
        length = st.selectbox(
            "Post Length",
            options=[
                "Short & Punchy (< 100 words)",
                "Medium (150 - 250 words)",
                "Long-Form Deep Dive (300+ words)",
            ],
            index=1,
        )

    c3, c4 = st.columns(2)
    with c3:
        include_hook = st.checkbox("Include Scroll-Stopping Hook", value=True)
    with c4:
        include_hashtags = st.checkbox("Include Hashtags", value=True)

    generate_clicked = st.button("✨ Generate Post", type="primary", use_container_width=True)

    if generate_clicked:
        if not groq_api_key:
            st.error("Please add your Groq API Key in the sidebar.")
        elif not topic.strip():
            st.warning("Please enter a topic or core idea first.")
        else:
            with st.spinner("Generating post with Groq..."):
                try:
                    post = generate_linkedin_post(
                        api_key=groq_api_key,
                        model=groq_model,
                        topic=topic,
                        audience=audience,
                        tone=tone,
                        length=length,
                        include_hook=include_hook,
                        include_hashtags=include_hashtags,
                    )
                    st.session_state.generated_post = post
                except Exception as e:
                    st.error(f"Groq API Error: {str(e)}")

# RIGHT COLUMN: Editor & Publisher
with col2:
    st.subheader("2. Edit & Publish")

    edited_post = st.text_area(
        "Post Preview (Editable)",
        value=st.session_state.generated_post,
        height=310,
        placeholder="Your generated LinkedIn post will appear here. You can edit it freely before publishing...",
    )
    # Keep session state synced with user edits
    st.session_state.generated_post = edited_post

    # Character Counter
    char_count = len(edited_post)
    if char_count > 3000:
        st.error(f"Character count: {char_count} / 3,000 (Exceeds LinkedIn limit!)")
    elif char_count > 2700:
        st.warning(f"Character count: {char_count} / 3,000 (Approaching limit)")
    else:
        st.caption(f"Character count: {char_count} / 3,000")

    st.divider()

    confirm_publish = st.checkbox("I have reviewed the post and am ready to publish it live to LinkedIn.")

    publish_clicked = st.button(
        "📤 Publish to LinkedIn",
        type="primary",
        disabled=not confirm_publish,
        use_container_width=True,
    )

    if publish_clicked:
        if not linkedin_token:
            st.error("Missing LinkedIn Access Token in the sidebar.")
        elif not linkedin_urn:
            st.error("Missing LinkedIn Author URN. Click 'Auto-Fetch My LinkedIn URN' in the sidebar.")
        elif not edited_post.strip():
            st.warning("Cannot publish an empty post.")
        elif char_count > 3000:
            st.error("Post exceeds LinkedIn's 3,000-character limit.")
        else:
            with st.spinner("Publishing to LinkedIn..."):
                success, message = publish_to_linkedin(linkedin_token, linkedin_urn, edited_post)
                if success:
                    st.success(message)
                    st.balloons()
                else:
                    st.error(message)
