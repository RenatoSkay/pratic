# app.py  ->  streamlit run app.py
import os, hashlib
import streamlit as st
from gtts import gTTS
from openai import OpenAI
from google import genai
from google.genai import types

st.set_page_config(page_title="Pratique Inglês", page_icon="🗣️")

def chave(nome):
    try:
        return st.secrets[nome]
    except Exception:
        return os.getenv(nome)

NIVEIS = {
    "Criança": "The student is a child. Use very short, simple sentences and easy words like animals, colors, food and family. Be playful and cheerful.",
    "Iniciante": "The student is a beginner. Use short sentences (max 8 words), present tense, and very common words. Speak slowly.",
    "Intermediário": "The student is intermediate. Use natural everyday English, some phrasal verbs, and ask follow-up questions.",
    "Avançado": "The student is advanced. Use natural, fluent English with idioms, and challenge them with opinions and debate.",
}

def montar_sistema(nivel):
    return (
        "You are a friendly English teacher having a spoken conversation with a Brazilian student. "
        + NIVEIS[nivel]
        + "\nAlways answer in this exact format:\n"
        "1) Your reply in English (short, 1-3 sentences, ending with a question).\n"
        "2) A line with only: ---\n"
        "3) In Portuguese (Brazil): the translation of your reply, then corrections of the "
        "student's last message (what was wrong and the right way), then one short tip. "
        "If the student made no mistakes, praise them briefly."
    )

def chat_gemini(sistema, msgs):
    c = genai.Client(api_key=chave("GEMINI_API_KEY"))
    conteudo = [
        types.Content(
            role="user" if m["role"] == "user" else "model",
            parts=[types.Part.from_text(text=m["content"])],
        )
        for m in msgs
    ]
    r = c.models.generate_content(
        model="gemini-2.5-flash",
        contents=conteudo,
        config=types.GenerateContentConfig(system_instruction=sistema),
    )
    return r.text

def chat_compat(base, chave_nome, modelo):
    def f(sistema, msgs):
        c = OpenAI(base_url=base, api_key=chave(chave_nome))
        r = c.chat.completions.create(
            model=modelo,
            messages=[{"role": "system", "content": sistema}] + msgs,
        )
        return r.choices[0].message.content
    return f

PROVEDORES = [
    ("Gemini", "GEMINI_API_KEY", chat_gemini),
    ("Groq", "GROQ_API_KEY",
     chat_compat("https://api.groq.com/openai/v1", "GROQ_API_KEY", "llama-3.3-70b-versatile")),
    ("OpenRouter", "OPENROUTER_API_KEY",
     chat_compat("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY",
                 "meta-llama/llama-3.3-70b-instruct:free")),
]

def responder(sistema, msgs):
    for nome, k, fn in PROVEDORES:
        if not chave(k):
            continue
        try:
            return fn(sistema, msgs), nome
        except Exception:
            continue
    raise RuntimeError("Nenhuma IA respondeu. Tente de novo em instantes.")

def transcrever(dados):
    if chave("GROQ_API_KEY"):
        try:
            c = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=chave("GROQ_API_KEY"))
            r = c.audio.transcriptions.create(
                model="whisper-large-v3-turbo",
                file=("fala.wav", dados),
                language="en",
            )
            return r.text
        except Exception:
            pass
    if chave("GEMINI_API_KEY"):
        c = genai.Client(api_key=chave("GEMINI_API_KEY"))
        r = c.models.generate_content(
            model="gemini-2.5-flash",
            contents=[
                types.Part.from_bytes(data=dados, mime_type="audio/wav"),
                "Transcribe exactly what the speaker said, in English. Output only the text.",
            ],
        )
        return r.text.strip()
    raise RuntimeError("Sem chave para transcrever.")

def falar(texto, lento):
    import io
    buf = io.BytesIO()
    gTTS(text=texto, lang="en", slow=lento).write_to_fp(buf)
    return buf.getvalue()

# ---------------- interface ----------------
st.title("🗣️ Pratique inglês com IA")

nivel = st.sidebar.selectbox("Nível", list(NIVEIS.keys()), index=1)
if st.sidebar.button("Nova conversa"):
    st.session_state.msgs = []
    st.session_state.ultimo_audio = None
    st.rerun()

st.session_state.setdefault("msgs", [])
st.session_state.setdefault("ultimo_audio", None)
st.session_state.setdefault("tocar", False)

if not st.session_state.msgs:
    st.info("Fale ou digite em inglês para começar. Ex.: Hello, my name is Renato.")

for i, m in enumerate(st.session_state.msgs):
    with st.chat_message(m["role"]):
        if m["role"] == "assistant":
            ingles, _, pt = m["content"].partition("---")
            st.markdown(f"**{ingles.strip()}**")
            if pt.strip():
                st.caption(pt.strip())
            if m.get("audio"):
                ultima = i == len(st.session_state.msgs) - 1
                st.audio(m["audio"], format="audio/mp3",
                         autoplay=ultima and st.session_state.tocar)
        else:
            st.write(m["content"])
st.session_state.tocar = False

gravacao = st.audio_input("🎤 Fale em inglês")
digitado = st.chat_input("Ou digite aqui")

texto = None
if gravacao is not None:
    dados = gravacao.getvalue()
    h = hashlib.md5(dados).hexdigest()
    if h != st.session_state.ultimo_audio:
        st.session_state.ultimo_audio = h
        with st.spinner("Ouvindo..."):
            try:
                texto = transcrever(dados)
            except Exception as e:
                st.error(f"Não consegui transcrever: {e}")
if digitado:
    texto = digitado

if texto:
    st.session_state.msgs.append({"role": "user", "content": texto})
    historico = [{"role": m["role"], "content": m["content"]} for m in st.session_state.msgs]
    with st.spinner("Pensando..."):
        try:
            resp, quem = responder(montar_sistema(nivel), historico)
            ingles = resp.partition("---")[0].strip()
            audio = falar(ingles, lento=nivel in ("Criança", "Iniciante"))
            st.session_state.msgs.append({"role": "assistant", "content": resp, "audio": audio})
            st.session_state.tocar = True
        except Exception as e:
            st.error(str(e))
    st.rerun()
