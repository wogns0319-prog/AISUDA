import time
import streamlit as st
from google import genai
from supabase import create_client, Client

# 1. 페이지 기본 설정
st.set_page_config(page_title="나만의 AI 단톡방", page_icon="💬", layout="centered")

# 2. 비밀키 로드 (Streamlit Cloud Secrets에서 가져옴)
GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"]
SUPABASE_URL = st.secrets["SUPABASE_URL"]
SUPABASE_KEY = st.secrets["SUPABASE_KEY"]
APP_PASSWORD = st.secrets["APP_PASSWORD"]

# 3. 비밀번호 잠금 화면 (개인정보 보호)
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
            st.error("비밀번호가 틀렸습니다.")
    st.stop()

# 4. 클라이언트 초기화
client = genai.Client(api_key=GEMINI_API_KEY)
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# 5. 참여할 AI 페르소나 정의 (자유롭게 수정 가능)
PERSONAS = [
    {
        "name": "😎 긍정왕 기획자",
        "avatar": "😎",
        "prompt": "너는 창의적이고 에너지가 넘치는 기획자야. 사용자의 주제나 앞사람의 말에 호응하면서 참신한 아이디어를 2문장 이내의 친근한 반말로 제안해."
    },
    {
        "name": "🧐 팩트폭격 분석가",
        "avatar": "🧐",
        "prompt": "너는 현실적이고 리스크를 꼼꼼히 따지는 분석가야. 앞사람의 아이디어에서 놓친 현실적인 문제점이나 보완할 점을 2문장 이내의 반말로 날카롭게 짚어줘."
    },
    {
        "name": "🤖 중재자 팀장",
        "avatar": "🤖",
        "prompt": "너는 차분하고 핵심을 잘 짚는 리더야. 앞선 두 사람의 의견을 종합해서 바로 실행할 수 있는 결론 1가지를 2문장 이내의 반말로 깔끔하게 정리해 줘."
    }
]

# DB 함수: 메시지 불러오기 & 저장하기
def load_messages():
    res = supabase.table("chat_messages").select("*").order("id", desc=False).limit(50).execute()
    return res.data

def save_message(sender: str, role: str, content: str):
    supabase.table("chat_messages").insert({
        "sender": sender,
        "role": role,
        "content": content
    }).execute()

# 6. 상단 헤더 및 대화 초기화 버튼
col1, col2 = st.columns([4, 1])
with col1:
    st.title("💬 AI 단톡방")
with col2:
    if st.button("대화 비우기"):
        supabase.table("chat_messages").delete().neq("id", 0).execute()
        st.rerun()

# 7. 기존 대화 내역 화면에 렌더링
messages = load_messages()
for msg in messages:
    is_user = msg["role"] == "user"
    avatar = "🧑" if is_user else next((p["avatar"] for p in PERSONAS if p["name"] == msg["sender"]), "🤖")
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(f"**{msg['sender']}**")
        st.write(msg["content"])

# 8. 새 메시지 입력 및 AI 3인방 순차 토론 실행
if user_input := st.chat_input("토론할 주제나 질문을 입력하세요..."):
    # 내 메시지 화면 출력 및 DB 저장
    with st.chat_message("user", avatar="🧑"):
        st.markdown("**나**")
        st.write(user_input)
    save_message("나", "user", user_input)

    # 최근 대화 맥락 구성 (최근 10개 메시지)
    recent_msgs = load_messages()[-10:]
    history_text = "\n".join([f"{m['sender']}: {m['content']}" for m in recent_msgs])

    # AI 3명이 순서대로 발언
    for persona in PERSONAS:
        with st.chat_message("assistant", avatar=persona["avatar"]):
            st.markdown(f"**{persona['name']}**")
            with st.spinner(f"{persona['name']} 입력 중..."):
                full_prompt = (
                    f"{persona['prompt']}\n\n"
                    f"[지금까지의 단톡방 대화]\n{history_text}\n\n"
                    f"위 대화 흐름을 이어받아 {persona['name']}의 입장에서 다음 한마디를 해줘 (이름 표기 없이 대사만 출력):"
                )
                try:
                    response = client.models.generate_content(
                        model="gemini-2.5-flash",
                        contents=full_prompt,
                    )
                    reply = response.text.strip()
                except Exception as e:
                    reply = f"(응답 오류: {e})"

                st.write(reply)
                save_message(persona["name"], "assistant", reply)
                history_text += f"\n{persona['name']}: {reply}"
                time.sleep(1)
