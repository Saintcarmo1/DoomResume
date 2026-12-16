"""Idioma e sotaque dos vídeos: muda o roteiro, as legendas (Whisper), o quiz e as vozes.

O padrão é português do Brasil. Cada idioma tem as vozes dele (o sotaque vem da referência que o
Qwen3-TTS clona): `narrador_animado` é a versão brasileira, `narrador_animado_en_us` a americana etc.
"""
from __future__ import annotations

PADRAO = "pt-BR"

IDIOMAS: dict[str, dict] = {
    "pt-BR": {
        "nome": "Português (Brasil)", "tts": "Portuguese", "whisper": "pt",
        "roteiro": "português do Brasil coloquial",
        "sotaque": ("Speaks Brazilian Portuguese from São Paulo, Brazil, with a natural Brazilian accent: "
                    "open vowels, 'de' and 'te' pronounced 'dji' and 'tchi', final 's' soft like 's' (not 'sh'), "
                    "relaxed paulistano rhythm. Absolutely no European Portuguese (Portugal) accent."),
        "texto_ref": ("Cara, cê não vai acreditar no que eu tô descobrindo hoje, sério. A gente acha que é difícil, "
                      "né, mas tá tudo ligado. Então presta atenção que eu vou te explicar rapidinho, beleza? "
                      "Vai ser legal demais."),
        "amostra": "Mano, presta atenção que isso aqui vai cair na sua prova, e eu vou te explicar em trinta segundos.",
        "quiz": ("Quiz rápido! {pergunta}? A: {a}. B: {b}. C: {c}.", "Resposta: letra {letra}, {certa}!"),
        "kokoro": ("p", "pm_alex", "pf_dora"),
    },
    "pt-PT": {
        "nome": "Português (Portugal)", "tts": "Portuguese", "whisper": "pt",
        "roteiro": "português europeu (de Portugal), com expressões de Lisboa",
        "sotaque": "Speaks European Portuguese from Lisbon, Portugal, with a natural Lisbon accent.",
        "texto_ref": ("Olha, tu não vais acreditar no que eu estou a descobrir hoje, a sério. Parece difícil, "
                      "mas está tudo ligado. Então presta atenção, que eu vou explicar-te num instante, está bem?"),
        "amostra": "Malta, prestem atenção que isto vai sair no teste, e eu explico-vos em trinta segundos.",
        "quiz": ("Quiz rápido! {pergunta}? A: {a}. B: {b}. C: {c}.", "Resposta: letra {letra}, {certa}!"),
        "kokoro": ("p", "pm_alex", "pf_dora"),
    },
    "es-419": {
        "nome": "Espanhol (América Latina)", "tts": "Spanish", "whisper": "es",
        "roteiro": "espanhol latino-americano neutro (como no México), coloquial",
        "sotaque": "Speaks Latin American Spanish with a natural, neutral Mexican accent. No Castilian (Spain) accent.",
        "texto_ref": ("Oye, no vas a creer lo que estoy descubriendo hoy, en serio. Parece difícil, pero todo está "
                      "conectado. Así que pon atención, que te lo explico rapidito, ¿va? Va a estar padrísimo."),
        "amostra": "Oye, pon atención que esto viene en tu examen, y te lo explico en treinta segundos.",
        "quiz": ("¡Quiz rápido! {pergunta}? A: {a}. B: {b}. C: {c}.", "Respuesta: la {letra}, ¡{certa}!"),
        "kokoro": ("e", "em_alex", "ef_dora"),
    },
    "es-ES": {
        "nome": "Espanhol (Espanha)", "tts": "Spanish", "whisper": "es",
        "roteiro": "espanhol da Espanha (castelhano), coloquial",
        "sotaque": "Speaks Castilian Spanish from Madrid, Spain, with a natural Spanish accent.",
        "texto_ref": ("Tío, no te vas a creer lo que estoy descubriendo hoy, en serio. Parece difícil, pero todo "
                      "está conectado. Así que atento, que te lo explico en un momento, ¿vale? Va a molar mucho."),
        "amostra": "Atento, que esto entra en el examen, y te lo explico en treinta segundos.",
        "quiz": ("¡Quiz rápido! {pergunta}? A: {a}. B: {b}. C: {c}.", "Respuesta: la {letra}, ¡{certa}!"),
        "kokoro": ("e", "em_alex", "ef_dora"),
    },
    "en-US": {
        "nome": "Inglês (Estados Unidos)", "tts": "English", "whisper": "en",
        "roteiro": "inglês americano coloquial",
        "sotaque": "Speaks American English with a natural General American accent.",
        "texto_ref": ("Dude, you're not gonna believe what I'm figuring out today, seriously. It sounds hard, "
                      "but it's all connected. So pay attention, 'cause I'm gonna explain it real quick, okay? "
                      "It's gonna be awesome."),
        "amostra": "Okay, pay attention, because this is going to be on your test, and I'll explain it in thirty seconds.",
        "quiz": ("Quick quiz! {pergunta}? A: {a}. B: {b}. C: {c}.", "Answer: {letra}, {certa}!"),
        "kokoro": ("a", "am_adam", "af_heart"),
    },
    "en-GB": {
        "nome": "Inglês (Reino Unido)", "tts": "English", "whisper": "en",
        "roteiro": "inglês britânico coloquial",
        "sotaque": "Speaks British English with a natural London accent.",
        "texto_ref": ("Mate, you won't believe what I'm working out today, honestly. It sounds tricky, but it's "
                      "all connected. So pay attention, because I'll explain it in a sec, alright? It's brilliant."),
        "amostra": "Right, pay attention, because this will be on your exam, and I'll explain it in thirty seconds.",
        "quiz": ("Quick quiz! {pergunta}? A: {a}. B: {b}. C: {c}.", "Answer: {letra}, {certa}!"),
        "kokoro": ("b", "bm_george", "bf_emma"),
    },
    "fr-FR": {
        "nome": "Francês (França)", "tts": "French", "whisper": "fr",
        "roteiro": "francês da França, coloquial",
        "sotaque": "Speaks French from Paris, France, with a natural Parisian accent.",
        "texto_ref": ("Franchement, tu ne vas pas croire ce que je découvre aujourd'hui. Ça a l'air difficile, mais "
                      "tout est lié. Alors fais bien attention, je t'explique ça vite fait, d'accord ? Ça va être génial."),
        "amostra": "Fais attention, parce que ça va tomber à ton examen, et je t'explique ça en trente secondes.",
        "quiz": ("Petit quiz ! {pergunta} ? A : {a}. B : {b}. C : {c}.", "Réponse : la {letra}, {certa} !"),
        "kokoro": ("f", "ff_siwis", "ff_siwis"),
    },
    "it-IT": {
        "nome": "Italiano (Itália)", "tts": "Italian", "whisper": "it",
        "roteiro": "italiano coloquial",
        "sotaque": "Speaks Italian with a natural accent from Rome, Italy.",
        "texto_ref": ("Ragazzi, non ci crederete a quello che sto scoprendo oggi, davvero. Sembra difficile, ma è "
                      "tutto collegato. Quindi state attenti, che ve lo spiego in un attimo, va bene? Sarà fantastico."),
        "amostra": "State attenti, perché questo esce all'esame, e ve lo spiego in trenta secondi.",
        "quiz": ("Quiz veloce! {pergunta}? A: {a}. B: {b}. C: {c}.", "Risposta: la {letra}, {certa}!"),
        "kokoro": ("i", "im_nicola", "if_sara"),
    },
}


def codigo(cfg_ou_codigo=None) -> str:
    """O idioma em uso: aceita o config inteiro, o código ou nada (padrão)."""
    c = cfg_ou_codigo
    if c is not None and not isinstance(c, str):
        try:
            c = c.get("idioma")
        except Exception:  # noqa: BLE001
            c = None
    return c if c in IDIOMAS else PADRAO


def info(cfg_ou_codigo=None) -> dict:
    return IDIOMAS[codigo(cfg_ou_codigo)]


def sufixo(cod: str) -> str:
    """Sufixo do nome das vozes de um idioma ('' no padrão): en-US -> '_en_us'."""
    cod = codigo(cod)
    return "" if cod == PADRAO else "_" + cod.lower().replace("-", "_")


def lista() -> list[dict]:
    return [{"id": k, "nome": v["nome"]} for k, v in IDIOMAS.items()]


def voz_no_idioma(nome: str, cod: str) -> str:
    """O nome da versão de uma voz no idioma pedido: narrador_animado -> narrador_animado_en_us."""
    base = str(nome or "")
    for outro in IDIOMAS:
        s = sufixo(outro)
        if s and base.endswith(s):
            base = base[: -len(s)]
            break
    return base + sufixo(cod)


def aplicar_no_config(cfg) -> None:
    """Troca no cfg as vozes (do banco e de reserva do Kokoro) pelas do idioma escolhido."""
    cod = codigo(cfg)
    n = cfg["narracao"]
    lang, masc, fem = IDIOMAS[cod]["kokoro"]
    n["kokoro_lang"] = lang
    if cod == PADRAO:
        return
    try:
        from . import vozes
        do_idioma = {v.nome for v in vozes.listar() if v.idioma == cod}  # ex.: uma gravação sua em inglês
    except Exception:  # noqa: BLE001
        do_idioma = set()

    def escolher(nome):
        return nome if nome in do_idioma else voz_no_idioma(nome, cod)
    if n.get("motor") == "qwen":
        n["voz"] = escolher(n.get("voz"))
    if n.get("voz_dialogo"):
        n["voz_dialogo"] = escolher(n.get("voz_dialogo"))
    if lang != "p":  # as vozes reserva padrão do Kokoro só falam português
        n["voz_reserva"], n["voz_reserva_dialogo"] = masc, fem
