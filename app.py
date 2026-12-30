import os
import streamlit as st
import streamlit.components.v1 as components
from openai import OpenAI
from google import genai
from google.genai import types

st.set_page_config(page_title="Pratique Inglês", page_icon="🗣️")

mic = components.declare_component(
    "mic",
    path=os.path.join(os.path.dirname(os.path.abspath(__file__)), "mic_component"),
)

def chave(nome):
    try:
        return st.secrets[nome]
    except Exception:
        return os.getenv(nome)

NIVEIS = {
    "Criança": "The student is a child. Use very short, simple sentences and easy words like animals, colors, food and family. Be playful and cheerful.",
    "Iniciante": "The student is a beginner. Use short sentences (max 8 words), present tense, and very common words.",
    "Intermediário": "The student is intermediate. Use natural everyday English, some phrasal verbs, and ask follow-up questions.",
    "Avançado": "The student is advanced. Use natural, fluent English with idioms, and challenge them with opinions and debate.",
}

def montar_sistema(nivel):
    return (
        "You are a friendly English teacher having a spoken conversation with a Brazilian student named Renato. "
        + NIVEIS[nivel]
        + "\nThe student's messages come from automatic speech recognition, which often mishears "
        "words because of a Brazilian accent. Some messages end with a list of other possible "
        "transcriptions. Use them and the context to guess what the student really meant. "
        "Never treat a probable recognition mistake as a grammar mistake. If a word looks "
        "misheard, say in Portuguese which word you think they meant and that the pronunciation "
        "may need practice. If you truly cannot understand, ask them to repeat.\n"
        "Always answer in this exact format:\n"
        "1) Your reply in English (short, 1-3 sentences, ending with a question). No emojis.\n"
        "2) A line with only: ---\n"
        "3) In Portuguese (Brazil): the translation of your reply, then corrections of the "
        "student's last message (what was wrong and the right way), then one short tip. "
        "If the student made no mistakes, praise them briefly."
    )

def chat_gemini(modelo):
    def f(sistema, msgs):
        c = genai.Client(api_key=chave("GEMINI_API_KEY"))
        conteudo = [
            types.Content(
                role="user" if m["role"] == "user" else "model",
                parts=[types.Part.from_text(text=m["content"])],
            )
            for m in msgs
        ]
        r = c.models.generate_content(
            model=modelo,
            contents=conteudo,
            config=types.GenerateContentConfig(system_instruction=sistema),
        )
        return r.text
    return f

def chat_compat(base, chave_nome, modelo):
    def f(sistema, msgs):
        c = OpenAI(base_url=base, api_key=chave(chave_nome), timeout=20)
        r = c.chat.completions.create(
            model=modelo,
            messages=[{"role": "system", "content": sistema}] + msgs,
        )
        return r.choices[0].message.content
    return f

PROVEDORES = [
    ("Gemini Lite", "GEMINI_API_KEY", chat_gemini("gemini-3.5-flash-lite")),
    ("Gemini", "GEMINI_API_KEY", chat_gemini("gemini-3.8-flash")),
    ("Groq", "GROQ_API_KEY",
     chat_compat("https://api.groq.com/openai/v1", "GROQ_API_KEY", "openai/gpt-oss-120b")),
    ("OpenRouter", "OPENROUTER_API_KEY",
     chat_compat("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY",
                 "meta-llama/llama-3.3-70b-instruct")),
]

def responder(sistema, msgs):
    erros = []
    for nome, k, fn in PROVEDORES:
        if not chave(k):
            erros.append(f"{nome}: chave não encontrada")
            continue
        try:
            return fn(sistema, msgs), nome
        except Exception as e:
            erros.append(f"{nome}: {str(e)[:150]}")
    raise RuntimeError(" | ".join(erros))

st.title("🗣️ Pratique inglês com IA")

nivel = st.sidebar.selectbox("Nível", list(NIVEIS.keys()), index=1)
if st.sidebar.button("Nova conversa"):
    st.session_state.msgs = []
    st.session_state.speak = ""
    st.rerun()

st.session_state.setdefault("msgs", [])
st.session_state.setdefault("ultimo_id", None)
st.session_state.setdefault("speak", "")
st.session_state.setdefault("speak_id", 0)

rate = 0.8 if nivel in ("Criança", "Iniciante") else 1.0

valor = mic(
    speak=st.session_state.speak,
    speak_id=st.session_state.speak_id,
    rate=rate,
    key="mic",
    default=None,
)

if valor and valor.get("id") != st.session_state.ultimo_id:
    st.session_state.ultimo_id = valor["id"]
    st.session_state.msgs.append({"role": "user", "content": valor["text"]})
    para_ia = list(st.session_state.msgs)
    outras = [a for a in valor.get("alts", []) if a and a != valor["text"]]
    if outras:
        para_ia[-1] = {
            "role": "user",
            "content": valor["text"] + "\n[Other possible transcriptions: " + " | ".join(outras) + "]",
        }
    try:
        resp, quem = responder(montar_sistema(nivel), para_ia)
        st.session_state.msgs.append({"role": "assistant", "content": resp})
        st.session_state.speak = resp.partition("---")[0].strip()
        st.session_state.speak_id += 1
    except Exception as e:
        st.session_state.msgs.append({"role": "assistant", "content": f"Erro: {e}"})
    st.rerun()

if not st.session_state.msgs:
    st.info("Toque em Começar a conversa e fale em inglês. Ex.: Hello, my name is Renato.")

for m in reversed(st.session_state.msgs):
    with st.chat_message(m["role"]):
        if m["role"] == "assistant":
            ingles, _, pt = m["content"].partition("---")
            st.markdown(f"**{ingles.strip()}**")
            if pt.strip():
                st.caption(pt.strip())
        else:
            st.write(m["content"])
