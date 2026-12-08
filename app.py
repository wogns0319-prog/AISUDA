import streamlit as st
import requests
from google import genai
from google.genai import types

st.set_page_config(page_title="AI 단톡방", page_icon="💬")

# 1. Secrets 로드 (공백 및 끝 슬래시 자동 제거)
GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"].strip()
SUPABASE_URL = st.secrets["SUPABASE_URL"].strip().rstrip("/")
SUPABASE_KEY = st.secrets["SUPABASE_KEY"].strip()
APP_PASSWORD = str(st.secrets["APP_PASSWORD"]).strip()

# 2. 입장 비밀번호 잠금
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    st.title("🔒 나만의 AI 단톡방")
    pwd = st.text_input("입장 비밀번호를 입력하세요", type="password")
    if st.button("입장하기"):
        if pwd == APP_PASSWORD:
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("비밀번호가 올바르지 않습니다.")
    st.stop()

# 3. Supabase REST API 직접 호출 헬퍼 (Python 3.14 호환)
REST_URL = f"{SUPABASE_URL}/rest/v1/chat_messages"
HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation",
}

def load_messages():
    r = requests.get(f"{REST_URL}?select=*&order=id.asc&limit=50", headers=HEADERS)
    if not r.ok:
        st.error(f"DB 조회 오류 ({r.status_code}): {r.text}")
        return []
    return r.json()

def save_message(sender, content):
    r = requests.post(REST_URL, headers=HEADERS, json={"sender": sender, "content": content})
    if not r.ok:
        st.error(f"DB 저장 오류 ({r.status_code}): {r.text}")

def clear_messages():
    requests.delete(f"{REST_URL}?id=gt.0", headers=HEADERS)

# 4. Gemini 클라이언트 및 AI 페르소나 설정
client = genai.Client(api_key=GEMINI_API_KEY)

PERSONAS = {
    "🧠 논리왕 클로드형": "당신은 냉철하고 논리적인 분석가입니다. 핵심을 짚어 2~3문장으로 간결하게 한국어로 답하세요.",
    "💡 창의왕 제미나이형": "당신은 아이디어가 넘치고 유쾌한 크리에이터입니다. 참신한 시각으로 2~3문장으로 한국어로 답하세요.",
    "🧐 현실주의 현실형": "당신은 실무와 현실적인 리스크를 따지는 현실주의자입니다. 2~3문장으로 한국어로 답하세요.",
}

# 5. 화면 UI 및 대화 루프
col1, col2 = st.columns([4, 1])
with col1:
    st.title("💬 AI 단톡방")
with col2:
    if st.button("대화 비우기"):
        clear_messages()
        st.rerun()

messages = load_messages()
for msg in messages:
    with st.chat_message("user" if msg["sender"] == "나" else "assistant"):
        st.markdown(f"**{msg['sender']}**: {msg['content']}")

if prompt := st.chat_input("AI들에게 주제를 던져보세요..."):
    save_message("나", prompt)
    with st.chat_message("user"):
        st.markdown(f"**나**: {prompt}")

    history_text = "\n".join([f"{m['sender']}: {m['content']}" for m in messages[-10:]])
    history_text += f"\n나: {prompt}"

    for name, role_prompt in PERSONAS.items():
        with st.chat_message("assistant"):
            with st.spinner(f"{name} 입력 중..."):
                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=f"{role_prompt}\n\n[지금까지의 단톡방 대화]\n{history_text}\n\n위 대화에 이어서 '{name}'으로서 자연스럽게 발언하세요.",
                )
                reply = response.text.strip()
                st.markdown(f"**{name}**: {reply}")
                save_message(name, reply)
                history_text += f"\n{name}: {reply}"
