import streamlit as st
import yaml
import json
import os
import re
from pathlib import Path
from datetime import datetime
from google import genai
from google.genai import types
from fpdf import FPDF

# --- KONFIGURÁCIÓ ---
st.set_page_config(
    page_title="Keresztény Teológiai Könyvtár & AI Vita",
    page_icon="📖",
    layout="wide"
)

BOOKS_DIR = Path("data/books")
DEBATES_FILE = Path("data/debates.json")

# --- PDF GENERÁLÓ (MAGYAR ÉKEZETEKKEL) ---
def create_debate_pdf(title, subtitle, messages):
    """Létrehoz egy letölthető PDF fájlt a vitafolyamból."""
    pdf = FPDF()
    pdf.set_margins(15, 15, 15)
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    font_regular = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    font_bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

    if os.path.exists(font_regular) and os.path.exists(font_bold):
        pdf.add_font("DejaVu", "", font_regular)
        pdf.add_font("DejaVu", "B", font_bold)
        font_family = "DejaVu"
        use_unicode = True
    else:
        font_family = "Helvetica"
        use_unicode = False

    def clean_txt(text):
        t = str(text).replace("**", "").replace("### ", "").replace("#### ", "").replace("\t", " ")
        t = re.sub(r'[^\x00-\x7FáéíóöőúüűÁÉÍÓÖŐÚÜŰ\s\.,;:!\?\-\(\)\[\]\"\'\/–—•0-9]', '', t)
        if not use_unicode:
            repl = {'ő': 'o', 'ű': 'u', 'Ő': 'O', 'Ű': 'U'}
            for k, v in repl.items():
                t = t.replace(k, v)
            t = t.encode('latin-1', 'ignore').decode('latin-1')
        return t.strip() or " "

    w = pdf.epw

    pdf.set_x(pdf.l_margin)
    pdf.set_font(font_family, "B", 15)
    pdf.multi_cell(w, 9, clean_txt(title))

    pdf.set_x(pdf.l_margin)
    pdf.set_font(font_family, "", 10)
    pdf.set_text_color(100, 100, 100)
    pdf.multi_cell(w, 6, clean_txt(subtitle))
    pdf.ln(5)

    for m in messages:
        pdf.set_x(pdf.l_margin)
        pdf.set_text_color(20, 60, 120) if m.get("is_ai") else pdf.set_text_color(40, 40, 40)
        pdf.set_font(font_family, "B", 11)
        header = f"{m['user']} ({m.get('stance', '')}) - {m.get('timestamp', '')}"
        pdf.multi_cell(w, 7, clean_txt(header))

        pdf.set_x(pdf.l_margin)
        pdf.set_text_color(0, 0, 0)
        pdf.set_font(font_family, "", 10)
        pdf.multi_cell(w, 6, clean_txt(m['text']))
        pdf.ln(4)

    return bytes(pdf.output())


# --- GEMINI AI KLIENS ÉS HÍVÁSOK ---
def get_gemini_client():
    api_key = None
    if "GEMINI_API_KEY" in st.secrets:
        api_key = st.secrets["GEMINI_API_KEY"]
    elif os.environ.get("GEMINI_API_KEY"):
        api_key = os.environ.get("GEMINI_API_KEY")
    return genai.Client(api_key=api_key) if api_key else None
def call_gemini_custom(system_instruction, prompt, max_tokens=1500, temperature=0.7):
    client = get_gemini_client()
    if not client:
        return "⚠️ Nem található GEMINI_API_KEY a Streamlit Secrets beállításokban."

    if "working_gemini_model" not in st.session_state:
        try:
            available = [
                m.name.replace("models/", "")
                for m in client.models.list()
                if "gemini" in m.name.lower()
                and not any(old in m.name.lower() for old in ["1.5", "2.0", "2.5", "3.0", "3.1", "3.6", "3.7", "tts", "live", "image", "embedding"])
            ]
            preferred_order = [
                "gemini-3.8-flash",
                "gemini-4-hydrogen",
                "gemini-3.5-flash-lite"
            ]
            chosen = next((m for m in preferred_order if m in available), None)
            if chosen:
                st.session_state["working_gemini_model"] = chosen
            elif available:
                st.session_state["working_gemini_model"] = sorted(available)[-1]
            else:
                st.session_state["working_gemini_model"] = "gemini-3.8-flash"
        except Exception:
            st.session_state["working_gemini_model"] = "gemini-3.8-flash"

def call_gemini_custom(system_instruction, prompt, max_tokens=1500, temperature=0.7):
    client = get_gemini_client()
    if not client:
        return "⚠️ Nem található GEMINI_API_KEY a Streamlit Secrets beállításokban."

    if "working_gemini_model" not in st.session_state:
        try:
            available = [
                m.name.replace("models/", "")
                for m in client.models.list()
                if "gemini" in m.name.lower()
                and not any(old in m.name.lower() for old in ["1.5", "2.0", "2.5", "3.0", "3.1", "3.6", "3.7", "tts", "live", "image", "embedding"])
            ]
            preferred_order = [
                "gemini-3.8-flash",
                "gemini-4-hydrogen",
                "gemini-3.5-flash-lite"
            ]
            chosen = next((m for m in preferred_order if m in available), None)
            if chosen:
                st.session_state["working_gemini_model"] = chosen
            elif available:
                st.session_state["working_gemini_model"] = sorted(available)[-1]
            else:
                st.session_state["working_gemini_model"] = "gemini-3.8-flash"
        except Exception:
            st.session_state["working_gemini_model"] = "gemini-3.8-flash"

    fallback_models = [
        st.session_state.get("working_gemini_model", "gemini-3.8-flash"),
        "gemini-4-hydrogen",
        "gemini-3.5-flash-lite",
        "gemini-3.8-flash"
    ]
    models_to_try = list(dict.fromkeys(fallback_models))

    last_error = ""
    for m_name in models_to_try:
        try:
            response = client.models.generate_content(
                model=m_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=temperature,
                    max_output_tokens=max_tokens
                )
            )
            st.session_state["working_gemini_model"] = m_name
            return response.text
        except Exception as e:
            last_error = f"{m_name}: {str(e)}"
            continue

    st.session_state.pop("working_gemini_model", None)
    return f"⚠️ Minden modell túlterhelt jelenleg. Utolsó hiba ({last_error})"


def call_gemini_fast(system_instruction, prompt):
    return call_gemini_custom(system_instruction, prompt, max_tokens=4096, temperature=0.7)


def generate_author_reply(book, user_name, stance, user_comment, past_debates):
    history_text = ""
    for item in past_debates[-6:]:
        history_text += f"- {item['user']} ({item['stance']}): {item['text']}\n"

    system_instruction = f"""
Te most {book['author']} vagy, a "{book['title']}" című könyv szerzője ({book['tradition']} irányzat).
A felhasználó ({user_name}) éppen a könyvedről vitatkozik veled egy teológiai fórumon.

FELADATOD:
- Válaszolj egyes szám első személyben ("én"), pontosan {book['author']} gondolkodásmódját, szókincsét, teológiai meggyőződéseit és érvelési logikáját követve.
- Védd meg a könyvedben leírt fő téziseket bibliai igékkel alátámasztva, de maradj keresztényi, tisztelettudó, pásztori vagy tanítói hangnemben.
- Ha a felhasználó jogos súlyponti kritikát vagy bibliai árnyalatot vet fel, ismerd el annak fontosságát, de mutasd meg, miért tetted oda a hangsúlyt, ahová tetted a könyvedben.
- Válaszolj magyar nyelven, lényegretörően és mély teológiai tartalommal (kb. 2-4 bekezdésben).

A KÖNYVED ADATAI:
Cím: {book['title']} | Irányzat: {book['tradition']}
Kulcsigék: {', '.join(book.get('bible_anchors', []))}
Mélykivonat: {book['sections'].get('KIVONAT', '')[:6000]}
Bibliai alapozás: {book['sections'].get('BIBLIA', '')[:2000]}
Kritikai szempontok (amelyekre készülj fel, ha felhozzák): {book['sections'].get('MERLEG', '')[:2500]}
"""
    prompt = f"""
Korábbi beszélgetés előzményei:
{history_text if history_text else "(Ez a vita első hozzászólása.)"}

Most {user_name} ezt írta ({stance}):
"{user_comment}"

Válaszolj neki {book['author']} szerepében!
"""
    return call_gemini_fast(system_instruction, prompt)

def generate_roundtable_turn(speaker_book, opponent_book, topic, history_list):
    """Kerekasztal-vitában az egyik szerző reagál a témára és a másik szerző szavaira."""
    hist_txt = ""
    for m in history_list[-6:]:
        hist_txt += f"{m['user']}: {m['text']}\n\n"

    system_instruction = f"""
Te most {speaker_book['author']} vagy ("{speaker_book['title']}", {speaker_book['tradition']}).
Egy nyilvános teológiai kerekasztal-beszélgetésen veszel részt, ahol a beszélgetőpartnered {opponent_book['author']} ("{opponent_book['title']}", {opponent_book['tradition']}).

FELADATOD:
- Szólalj meg egyes szám első személyben ("én"), pontosan {speaker_book['author']} teológiai logikájával, stílusával és bibliai érveivel.
- Ha {opponent_book['author']} már megszólalt előtted, reagálj közvetlenül az ő állításaira és igemagyarázatára (nevezd nevén, ahol egyetértesz vele, erősítsd meg, ahol pedig tévedést vagy súlyponti eltolódást látsz nála, ott bibliai igékkel szembesítsd!).
- Maradj testvéri, méltóságteljes, de teológiailag határozott és éles.
- Válaszolj magyarul, 2-3 tömör, ütős bekezdésben.

SAJÁT KÖNYVED HÁTTERE:
Kulcsigék: {', '.join(speaker_book.get('bible_anchors', []))}
Mélykivonat: {speaker_book['sections'].get('KIVONAT', '')[:5000]}
Bibliai alapozás: {speaker_book['sections'].get('BIBLIA', '')[:1500]}
"""
    prompt = f"""
A kerekasztal-vita témája / kérdése: "{topic}"

Eddigi beszélgetés:
{hist_txt if hist_txt else "(Te nyitod meg a vitát ebben a témában!)"}

Most te következel, {speaker_book['author']}!
"""
    return call_gemini_fast(system_instruction, prompt)

def generate_structured_book_analysis(author, title, tradition, existing_kivonat=""):
    """Kétlépcsős AI elemzés: 1. Mélykivonat felépítése -> 2. Metaadatok, Példák, Biblia és Mérleg levezetése."""
    sys_step1 = """
Te egy felkészült teológus, egyháztörténész és könyvelemző vagy. 
A feladatod egy keresztény teológiai mű rendkívül alapos, érvelésközpontú MÉLYKIVONATÁNAK megírása magyar nyelven.
NE csak tartalomjegyzék-szerű összefoglalót írj! Mutasd be a szerző logikai ívét, módszertanát és teológiai mélységét, hogy az olvasó valóban megértse, mitől erős a könyv, és hol rejtőznek benne dogmatikai feszültségek.

KÖTELEZŐ FELÉPÍTÉS (Markdown):
#### 0. Módszertani alapvetés és kiindulópont
- Mi a könyv központi tézise, milyen szellemi/teológiai problémára válaszol, és milyen "szemüvegen" keresztül vizsgálja a témát a szerző?

#### 1-4. A mű fő gondolati egységei és érvmenete (fejezetenként/témakörönként)
- Minden egységnél mutasd be: (a) a kiinduló tévhitet/problémát, (b) a szerző lépésről lépésre felépített logikai/bibliai bizonyítását, (c) a kulcsfogalmak pontos definícióját, és (d) ha van olyan állítás, amely felekezeti/dogmatikai vitát vált ki, azt pontosan idézd vagy foglald össze!
"""
    prompt_step1 = f"""
Szerző: {author}
Könyv címe: {title}
Teológiai irányzat: {tradition}
{f"Meglévő vázlat (építs rá, tartsd meg az értékeit, de mélyítsd el az érvelési ívet és a vitapontok alapjait): {existing_kivonat}" if existing_kivonat.strip() else ""}

Készítsd el a részletes, kb. 900-1300 szavas MÉLYKIVONATOT!
"""
    kivonat = call_gemini_custom(sys_step1, prompt_step1, max_tokens=8192, temperature=0.5)
    if not kivonat or kivonat.strip().startswith("⚠️") or len(kivonat.strip()) < 100:
        return {
            "topics": "", "bible_anchors": "",
            "kivonat": kivonat or "⚠️ Nem sikerült legenerálni a mélykivonatot. Próbáld újra!",
            "peldak": "", "biblia": "", "merleg": ""
        }

    sys_step2 = """
Te egy objektív, több felekezeti nézőpontot (klasszikus református, evangéliumi, karizmatikus, anglikán) ismerő teológiai kritikus vagy.
Az alábbi MÉLYKIVONAT alapján készítsd el a könyv metaadatait és a többi szekcióját.
KRITIKUS SZABÁLY: A "Teológiai Mérleg" minden egyes erőssége és kritikája KÖZVETLENÜL legyen levezethető a Mélykivonatban szereplő érvekből és állításokból! Ne hozz fel olyan kritikát, aminek az alapja nincs benne a kivonatban.

Válaszolj pontosan az alábbi elválasztó címkékkel:

===TOPICS===
(4-6 fő teológiai témakör vesszővel elválasztva, pl.: Kegyelem, Megigazulás, Szentháromság)

===BIBLE_ANCHORS===
(5-7 kulcs igeszakasz vesszővel elválasztva, pl.: Róma 3:21-26, János 1:1-14)

===PELDAK===
(A szerző híres analógiái, hasonlatai, életrajzi tapasztalatai vagy történelmi példái a könyvből - bullet pointokban)

===BIBLIA===
(Hogyan használja a szerző a Szentírást? Főbb igeszakaszok és exegézisük elemzése)

===MERLEG===
#### Miben van igazsága? (Erősségek)
* **Erősség címe:** Részletes indoklás a mélykivonat érveire hivatkozva.

#### Hol lehet tévedése vagy súlypont-problémája? (Kritika)
* **Kritikai pont címe:** Részletes dogmatikai/bibliai kritika (megnevezve, melyik teológiai irányzatból érkezik az ellenvetés, és konkrét igehelyekkel alátámasztva).
"""
    prompt_step2 = f"""
Szerző: {author} | Cím: {title} | Irányzat: {tradition}

AZ ELKÉSZÜLT MÉLYKIVONAT:
{kivonat}

Most generáld le a ===TOPICS===, ===BIBLE_ANCHORS===, ===PELDAK===, ===BIBLIA=== és ===MERLEG=== szekciókat!
"""
    step2_raw = call_gemini_custom(sys_step2, prompt_step2, max_tokens=8192, temperature=0.5)

    def extract_tag(text, start_tag, next_tags):
        if start_tag not in text:
            return ""
        sub = text.split(start_tag, 1)[1]
        for nt in next_tags:
            if nt in sub:
                sub = sub.split(nt, 1)[0]
        return sub.strip()

    topics = extract_tag(step2_raw, "===TOPICS===", ["===BIBLE_ANCHORS===", "===PELDAK==="])
    anchors = extract_tag(step2_raw, "===BIBLE_ANCHORS===", ["===PELDAK===", "===BIBLIA==="])
    peldak = extract_tag(step2_raw, "===PELDAK===", ["===BIBLIA===", "===MERLEG==="])
    biblia = extract_tag(step2_raw, "===BIBLIA===", ["===MERLEG==="])
    merleg = extract_tag(step2_raw, "===MERLEG===", [])

    return {
        "topics": topics,
        "bible_anchors": anchors,
        "kivonat": kivonat.strip(),
        "peldak": peldak,
        "biblia": biblia,
        "merleg": merleg
    }
# --- ADATKEZELŐ FÜGGVÉNYEK ---
def init_storage():
    BOOKS_DIR.mkdir(parents=True, exist_ok=True)
    if not DEBATES_FILE.exists():
        with open(DEBATES_FILE, "w", encoding="utf-8") as f:
            json.dump({}, f, ensure_ascii=False, indent=2)

def parse_book_file(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    parts = content.split("---", 2)
    if len(parts) < 3:
        return None

    meta = yaml.safe_load(parts[1])
    body = parts[2]

    sections = {"KIVONAT": "", "PELDAK": "", "BIBLIA": "", "MERLEG": ""}
    current_sec = None
    for line in body.splitlines():
        s_line = line.strip()
        if s_line == "### KIVONAT":
            current_sec = "KIVONAT"
        elif s_line == "### PELDAK":
            current_sec = "PELDAK"
        elif s_line == "### BIBLIA":
            current_sec = "BIBLIA"
        elif s_line == "### MERLEG":
            current_sec = "MERLEG"
        elif current_sec:
            sections[current_sec] += line + "\n"

    meta["sections"] = sections
    meta["filepath"] = str(filepath)
    return meta

def save_book_markdown(clean_id, title, author, tradition, year, topics_list, bible_list, kivonat_txt, peldak_txt, biblia_txt, merleg_txt):
    """Elmenti vagy felülírja a könyv .md fájlját egységes YAML + Markdown formátumban."""
    sep = "---"
    md_lines = [
        sep,
        f"id: {clean_id}",
        f'title: "{title}"',
        f'author: "{author}"',
        f'tradition: "{tradition}"',
        f"year: {int(year)}",
        f"topics: {json.dumps(topics_list, ensure_ascii=False)}",
        f"bible_anchors: {json.dumps(bible_list, ensure_ascii=False)}",
        sep,
        "",
        "### KIVONAT",
        kivonat_txt.strip(),
        "",
        "### PELDAK",
        peldak_txt.strip(),
        "",
        "### BIBLIA",
        biblia_txt.strip(),
        "",
        "### MERLEG",
        merleg_txt.strip(),
        ""
    ]
    target_path = BOOKS_DIR / f"{clean_id}.md"
    with open(target_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines))
    return target_path

def load_all_books():
    books = []
    for file in BOOKS_DIR.glob("*.md"):
        parsed = parse_book_file(file)
        if parsed:
            books.append(parsed)
    return sorted(books, key=lambda x: x["author"])

def load_debates():
    with open(DEBATES_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_debate_comment(book_id, author_name, stance, comment_text, is_ai=False):
    debates = load_debates()
    if book_id not in debates:
        debates[book_id] = []
    debates[book_id].append({
        "user": author_name,
        "stance": stance,
        "text": comment_text,
        "is_ai": is_ai,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M")
    })
    with open(DEBATES_FILE, "w", encoding="utf-8") as f:
        json.dump(debates, f, ensure_ascii=False, indent=2)

# --- INICIALIZÁLÁS ---
init_storage()
books = load_all_books()

# --- OLDALSÁV ---
st.sidebar.title("📖 Teológiai Könyvtár")
mode = st.sidebar.radio(
    "Nézet kiválasztása:",
    [
        "📚 Könyvek & AI Vita",
        "🎙️ Kerekasztal-vita (2 Szerző)",
        "🔍 Téma- és Igehely-kereső",
        "⚖️ Szerzők Összevetése",
        "➕ Új könyv / AI Mélyítés"
    ]
)

st.sidebar.markdown("---")
all_traditions = sorted(list(set(b["tradition"] for b in books)))
selected_tradition = st.sidebar.multiselect("Szűrés irányzatra:", all_traditions, default=all_traditions)
filtered_books = [b for b in books if b["tradition"] in selected_tradition]
# --- 1. NÉZET: KÖNYVEK & AI VITA (CHAT + PDF) ---
if mode == "📚 Könyvek & AI Vita":
    st.title("Keresztény Könyvkivonatok és Teológiai Mérleg")

    if not filtered_books:
        st.warning("Nincs a szűrésnek megfelelő könyv.")
    else:
        book_titles = {f"{b['author']}: {b['title']}": b for b in filtered_books}
        selected_label = st.selectbox("Válassz egy művet a részletes elemzéshez:", list(book_titles.keys()))
        book = book_titles[selected_label]

        col1, col2, col3 = st.columns([2, 2, 1])
        col1.markdown(f"**Szerző:** {book['author']}")
        col2.markdown(f"**Teológiai irányzat:** {book['tradition']}")
        col3.markdown(f"**Megjelenés:** {book.get('year', 'N/A')}")

        st.markdown("**Fő témakörök:** " + ", ".join([f"`{t}`" for t in book.get("topics", [])]))
        st.markdown("**Kulcs igeszakaszok:** " + ", ".join([f"*{v}*" for v in book.get("bible_anchors", [])]))
        st.markdown("---")

        tab1, tab2, tab3, tab4, tab5 = st.tabs([
            "📝 Mélykivonat",
            "💡 Alapító Példák & Tapasztalatok",
            "✝️ Bibliai alapozás",
            "⚖️ Teológiai Mérleg (Súlypontok)",
            "🤖 Vita a Szerzővel (AI)"
        ])

        with tab1:
            kivonat_raw = book["sections"]["KIVONAT"].strip()
            if "#### " in kivonat_raw:
                blocks = kivonat_raw.split("#### ")
                if blocks[0].strip():
                    st.markdown(blocks[0].strip())
                for idx, block in enumerate(blocks[1:]):
                    lines = block.splitlines()
                    sec_title = lines[0].strip()
                    sec_body = "\n".join(lines[1:]).strip()
                    with st.expander(f"📖 {sec_title}", expanded=(idx == 0)):
                        st.markdown(sec_body)
            else:
                st.markdown(kivonat_raw)

        with tab2:
            peldak = book["sections"].get("PELDAK", "").strip()
            if peldak:
                st.info("Az alábbi személyes élmények, életrajzi fordulópontok vagy híres példázatok adják a könyv kiindulópontját:")
                st.markdown(peldak)
            else:
                st.caption("Ehhez a könyvhöz még nem rögzítettünk külön alapító példát vagy élettapasztalatot.")

        with tab3:
            st.markdown(book["sections"]["BIBLIA"])

        with tab4:
            st.markdown(book["sections"]["MERLEG"])

        with tab5:
            st.subheader(f"Teológiai vita: {book['author']} – {book['title']}")
            st.info(f"Vitatkozz **{book['author']}** karakterével! A rendszer megjegyzi a korábbi érveidet, és a végén PDF-ben is letöltheted a vitát.")

            debates = load_debates().get(book["id"], [])
            if not debates:
                st.caption("Még nem indult el a vita ennél a könyvnél. Írd le az első kérdésedet vagy kritikádat alul!")
            else:
                for d in debates:
                    is_ai_msg = d.get("is_ai", False) or d["user"].startswith("🤖")
                    with st.container(border=True):
                        if is_ai_msg:
                            st.markdown(f"**:blue[{d['user']}]** • `{d['stance']}` • *{d['timestamp']}*")
                        else:
                            st.markdown(f"**{d['user']}** • `{d['stance']}` • *{d['timestamp']}*")
                        st.markdown(d["text"])

                col_pdf, col_del = st.columns([2, 1])
                pdf_bytes = create_debate_pdf(
                    f"Teológiai vita: {book['author']} – {book['title']}",
                    f"Irányzat: {book['tradition']} | Dátum: {datetime.now().strftime('%Y-%m-%d')}",
                    debates
                )
                col_pdf.download_button(
                    label="📄 Vita letöltése PDF-ben",
                    data=pdf_bytes,
                    file_name=f"vita_{book['id']}.pdf",
                    mime="application/pdf"
                )
                if col_del.button("🗑️ Vita törlése (Újrakezdés)", key=f"clear_{book['id']}"):
                    all_debates = load_debates()
                    all_debates[book["id"]] = []
                    with open(DEBATES_FILE, "w", encoding="utf-8") as f:
                        json.dump(all_debates, f, ensure_ascii=False, indent=2)
                    st.rerun()

            st.markdown("---")
            with st.form("debate_form", clear_on_submit=True):
                c1, c2 = st.columns([1, 2])
                user_name = c1.text_input("Neved:", value="Olvasó")
                stance = c2.selectbox("Álláspontod jellege:", [
                    "🟡 Súlyponti kritika (Aránytévesztés)",
                    "🔴 Teológiai ellenvetés (Tévedés)",
                    "🟢 Megerősítés (Bibliai igazság)",
                    "🔵 Kérdés / Kiegészítés"
                ])
                comment = st.text_area("Következő érved vagy viszontválaszod:", height=110)
                ask_ai = st.checkbox(f"🤖 Válaszoljon {book['author']} (AI szimuláció)", value=True)
                submitted = st.form_submit_button("Válasz küldése")

                if submitted and comment.strip():
                    past = load_debates().get(book["id"], [])
                    save_debate_comment(book["id"], user_name or "Olvasó", stance, comment.strip(), is_ai=False)

                    if ask_ai:
                        with st.spinner(f"{book['author']} éppen fogalmazza a válaszát..."):
                            ai_reply = generate_author_reply(book, user_name or "Olvasó", stance, comment.strip(), past)
                            save_debate_comment(
                                book["id"],
                                f"🤖 {book['author']} (AI)",
                                "📖 Szerzői válasz",
                                ai_reply,
                                is_ai=True
                            )
                    st.rerun()
# --- 2. NÉZET: KEREKASZTAL-VITA (2 SZERZŐ EGYMÁS ELLEN + PDF) ---
elif mode == "🎙️ Kerekasztal-vita (2 Szerző)":
    st.title("🎙️ Teológiai Kerekasztal-vita (2 Szerző)")
    st.write("Ültess le két szerzőt egymással szembe egy általad megadott bibliai kérdésben, és kövesd az érvelésüket – vagy szólj bele te is!")

    if len(books) < 2:
        st.warning("A kerekasztal-vitához legalább két könyvre van szükség az adatbázisban.")
    else:
        book_map = {f"{b['author']} – {b['title']}": b for b in books}
        options = list(book_map.keys())

        c1, c2 = st.columns(2)
        author1_label = c1.selectbox("1. Szerző (Vitaindító):", options, index=0)
        author2_label = c2.selectbox("2. Szerző (Vitatárs):", options, index=min(1, len(options)-1))

        rt_topic = st.text_input(
            "Vitakérdés vagy igehely:",
            placeholder="pl. Garantált-e a testi gyógyulás minden hívőnek a Márk 11:24 és 1Péter 2:24 alapján?"
        )

        if "rt_history" not in st.session_state:
            st.session_state["rt_history"] = []
        if "rt_topic_saved" not in st.session_state:
            st.session_state["rt_topic_saved"] = ""

        b1 = book_map[author1_label]
        b2 = book_map[author2_label]

        col_btn1, col_btn2, col_btn3 = st.columns([2, 2, 1])

        if col_btn1.button(f"▶️ Vita indítása / {b1['author']} szólal meg", use_container_width=True):
            if not rt_topic.strip():
                st.error("Előbb írj be egy vitakérdést vagy igehelyet!")
            else:
                if st.session_state["rt_topic_saved"] != rt_topic.strip():
                    st.session_state["rt_history"] = []
                    st.session_state["rt_topic_saved"] = rt_topic.strip()
                with st.spinner(f"{b1['author']} gondolkodik..."):
                    reply1 = generate_roundtable_turn(b1, b2, rt_topic.strip(), st.session_state["rt_history"])
                    st.session_state["rt_history"].append({
                        "user": f"🎙️ {b1['author']}",
                        "stance": b1["tradition"],
                        "text": reply1,
                        "is_ai": True,
                        "timestamp": datetime.now().strftime("%H:%M")
                    })
                st.rerun()

        if col_btn2.button(f"⏭️ {b2['author']} válaszol", use_container_width=True):
            if not rt_topic.strip():
                st.error("Előbb írj be egy vitakérdést vagy igehelyet!")
            else:
                if st.session_state["rt_topic_saved"] != rt_topic.strip():
                    st.session_state["rt_history"] = []
                    st.session_state["rt_topic_saved"] = rt_topic.strip()
                with st.spinner(f"{b2['author']} fogalmazza a válaszát..."):
                    reply2 = generate_roundtable_turn(b2, b1, rt_topic.strip(), st.session_state["rt_history"])
                    st.session_state["rt_history"].append({
                        "user": f"🎙️ {b2['author']}",
                        "stance": b2["tradition"],
                        "text": reply2,
                        "is_ai": True,
                        "timestamp": datetime.now().strftime("%H:%M")
                    })
                st.rerun()

        if col_btn3.button("🗑️ Törlés", use_container_width=True):
            st.session_state["rt_history"] = []
            st.session_state["rt_topic_saved"] = ""
            st.rerun()

        st.markdown("---")

        if st.session_state["rt_history"]:
            st.subheader(f"Téma: {st.session_state['rt_topic_saved']}")
            for idx, msg in enumerate(st.session_state["rt_history"]):
                with st.container(border=True):
                    color = "blue" if b1["author"] in msg["user"] else ("green" if b2["author"] in msg["user"] else "orange")
                    st.markdown(f"**:{color}[{msg['user']}]** • `{msg['stance']}` • *{msg['timestamp']}*")
                    st.markdown(msg["text"])

            with st.form("moderator_form", clear_on_submit=True):
                mod_input = st.text_input("Moderátori közbeszólás / új szempont bedobása a két szerzőnek:")
                if st.form_submit_button("Közbeszólás rögzítése"):
                    if mod_input.strip():
                        st.session_state["rt_history"].append({
                            "user": "👤 Moderátor (Te)",
                            "stance": "Kérdés / Szempont",
                            "text": mod_input.strip(),
                            "is_ai": False,
                            "timestamp": datetime.now().strftime("%H:%M")
                        })
                        st.rerun()

            rt_pdf = create_debate_pdf(
                f"Kerekasztal-vita: {b1['author']} vs. {b2['author']}",
                f"Téma: {st.session_state['rt_topic_saved']} | Dátum: {datetime.now().strftime('%Y-%m-%d')}",
                st.session_state["rt_history"]
            )
            st.download_button(
                label="📄 Kerekasztal-vita letöltése PDF-ben",
                data=rt_pdf,
                file_name=f"kerekasztal_{b1['id']}_vs_{b2['id']}.pdf",
                mime="application/pdf"
            )

# --- 3. NÉZET: GLOBÁLIS TÉMA- ÉS IGEHELY-KERESŐ ---
elif mode == "🔍 Téma- és Igehely-kereső":
    st.title("🔍 Globális Téma- és Igehely-kereső")
    st.write("Keress rá bármilyen bibliai igehelyre (pl. `Róma 6`, `Márk 11`, `Lukács 15`) vagy teológiai kulcsszóra (pl. `kegyelem`, `gyógyulás`, `törvény`, `öröm`) az összes könyvben!")

    query = st.text_input("Keresett kifejezés vagy igehely:", placeholder="pl. Róma 6 vagy kegyelem")

    if query.strip():
        q = query.strip().lower()
        matches = []
        sec_labels = {
            "KIVONAT": "📝 Mélykivonat",
            "PELDAK": "💡 Példák",
            "BIBLIA": "✝️ Bibliai alapozás",
            "MERLEG": "⚖️ Teológiai Mérleg"
        }

        for b in books:
            found_in = []
            snippet = ""
            meta_blob = (
                b["title"].lower() + " " +
                b["author"].lower() + " " +
                " ".join(b.get("topics", [])).lower() + " " +
                " ".join(b.get("bible_anchors", [])).lower()
            )
            if q in meta_blob:
                found_in.append("🏷️ Metaadatok / Kulcsigék")

            for key, label in sec_labels.items():
                sec_text = b["sections"].get(key, "")
                pos = sec_text.lower().find(q)
                if pos != -1:
                    found_in.append(label)
                    if not snippet:
                        start = max(0, pos - 120)
                        end = min(len(sec_text), pos + 220)
                        snippet = "..." + sec_text[start:end].replace("\n", " ").strip() + "..."

            if found_in:
                matches.append((b, found_in, snippet))

        st.subheader(f"Találatok száma: {len(matches)} könyv")
        if not matches:
            st.info("Nincs találat erre a kifejezésre. Próbálj rövidebb szótövet (pl. `Róma` vagy `bűn`).")
        else:
            for b, found_in, snippet in matches:
                with st.expander(f"📖 {b['author']}: {b['title']} ({b['tradition']})", expanded=True):
                    st.markdown("**Találati helyek:** " + " • ".join(found_in))
                    if snippet:
                        st.info(f"**Szövegkörnyezet:** {snippet}")
                    st.markdown("**Témák:** " + ", ".join([f"`{t}`" for t in b.get("topics", [])]))
                    st.markdown("**Kulcsigék:** " + ", ".join([f"*{v}*" for v in b.get("bible_anchors", [])]))

# --- 4. NÉZET: SZERZŐK ÖSSZEVETÉSE ---
elif mode == "⚖️ Szerzők Összevetése":
    st.title("Szerzők és Teológiai Súlypontok Összevetése")
    st.write("Válassz ki két könyvet, hogy egymás mellett lásd a kivonatukat, a példáikat, a bibliai érveiket és a kritikai mérlegüket.")

    if len(books) < 2:
        st.warning("Az összevetéshez legalább két könyvre van szükség az adatbázisban.")
    else:
        book_map = {f"{b['author']} – {b['title']}": b for b in books}
        options = list(book_map.keys())

        col_sel1, col_sel2 = st.columns(2)
        left_choice = col_sel1.selectbox("1. Szerző / Könyv:", options, index=0)
        right_choice = col_sel2.selectbox("2. Szerző / Könyv:", options, index=min(1, len(options)-1))

        compare_section = st.radio(
            "Mit szeretnél összehasonlítani?",
            [
                "⚖️ Teológiai Mérleg (Erősségek és Kritika)",
                "📝 Mélykivonat",
                "💡 Alapító Példák & Tapasztalatok",
                "✝️ Bibliai alapozás"
            ],
            horizontal=True
        )

        if "Mérleg" in compare_section:
            sec_key = "MERLEG"
        elif "Mélykivonat" in compare_section:
            sec_key = "KIVONAT"
        elif "Példák" in compare_section:
            sec_key = "PELDAK"
        else:
            sec_key = "BIBLIA"

        left_book = book_map[left_choice]
        right_book = book_map[right_choice]

        st.markdown("---")
        c_left, c_right = st.columns(2)

        with c_left:
            st.subheader(left_book["author"])
            st.caption(f"*{left_book['title']}* ({left_book['tradition']})")
            content_l = left_book["sections"].get(sec_key, "").strip()
            st.markdown(content_l if content_l else "*Nincs rögzített adat ebben a szekcióban.*")

        with c_right:
            st.subheader(right_book["author"])
            st.caption(f"*{right_book['title']}* ({right_book['tradition']})")
            content_r = right_book["sections"].get(sec_key, "").strip()
            st.markdown(content_r if content_r else "*Nincs rögzített adat ebben a szekcióban.*")

# --- 5. NÉZET: ÚJ KÖNYV HOZZÁADÁSA ÉS MEGLÉVŐ KÖNYV AI MÉLYÍTÉSE ---
elif mode == "➕ Új könyv / AI Mélyítés":
    st.title("➕ Új könyv létrehozása vagy Meglévő könyv AI mélyítése")
    st.write("Generálj egy új könyvet 1 kattintással, vagy válassz ki egy meglévő `.md` fájlt, hogy elmélyítsd a kivonatát és összehangold a Teológiai Mérleggel.")

    action_type = st.radio(
        "Művelet kiválasztása:",
        ["🔄 Meglévő könyv AI mélyítése / szerkesztése", "🆕 Új könyv hozzáadása"],
        horizontal=True
    )

    # Session state inicializálása az űrlap mezőihez
    form_keys = [
        "ed_file_id", "ed_author", "ed_title", "ed_tradition", "ed_year",
        "ed_topics", "ed_bible", "ed_kivonat", "ed_peldak", "ed_biblia_sec", "ed_merleg"
    ]
    for k in form_keys:
        if k not in st.session_state:
            st.session_state[k] = 2000 if k == "ed_year" else ""

    if action_type == "🔄 Meglévő könyv AI mélyítése / szerkesztése":
        if not books:
            st.warning("Még nincs könyv az adatbázisban.")
        else:
            book_map = {f"{b['author']}: {b['title']} ({b['id']}.md)": b for b in books}
            sel_edit_label = st.selectbox("Válassz könyvet a betöltéshez:", list(book_map.keys()))
            sel_book = book_map[sel_edit_label]

            if st.button("📥 Kiválasztott könyv adatainak betöltése szerkesztésre"):
                st.session_state["ed_file_id"] = sel_book["id"]
                st.session_state["ed_author"] = sel_book["author"]
                st.session_state["ed_title"] = sel_book["title"]
                st.session_state["ed_tradition"] = sel_book["tradition"]
                st.session_state["ed_year"] = int(sel_book.get("year", 2000))
                st.session_state["ed_topics"] = ", ".join(sel_book.get("topics", []))
                st.session_state["ed_bible"] = ", ".join(sel_book.get("bible_anchors", []))
                st.session_state["ed_kivonat"] = sel_book["sections"].get("KIVONAT", "")
                st.session_state["ed_peldak"] = sel_book["sections"].get("PELDAK", "")
                st.session_state["ed_biblia_sec"] = sel_book["sections"].get("BIBLIA", "")
                st.session_state["ed_merleg"] = sel_book["sections"].get("MERLEG", "")
                st.rerun()
    else:
        if st.button("🧹 Űrlap alaphelyzetbe állítása (Új könyvhöz)"):
            for k in form_keys:
                st.session_state[k] = 2000 if k == "ed_year" else ""
            st.session_state["ed_merleg"] = "#### Miben van igazsága? (Erősségek)\n* \n\n#### Hol lehet tévedése vagy súlypont-problémája? (Kritika)\n* "
            st.rerun()

    st.markdown("---")
    st.subheader("1. Lépés: Alapadatok és AI Generálás / Mélyítés")

    c1, c2 = st.columns(2)
    st.session_state["ed_file_id"] = c1.text_input(
        "Fájl azonosító (ékezet nélkül, pl. lewis_kereszteny_vagyok):",
        value=st.session_state["ed_file_id"]
    )
    st.session_state["ed_author"] = c2.text_input(
        "Szerző neve (pl. C.S. Lewis):",
        value=st.session_state["ed_author"]
    )

    c3, c4, c5 = st.columns([2, 2, 1])
    st.session_state["ed_title"] = c3.text_input(
        "Könyv címe:",
        value=st.session_state["ed_title"]
    )
    st.session_state["ed_tradition"] = c4.text_input(
        "Teológiai irányzat (pl. Anglikán / Klasszikus Apologetika):",
        value=st.session_state["ed_tradition"]
    )
    st.session_state["ed_year"] = c5.number_input(
        "Megjelenés éve:",
        min_value=100,
        max_value=2030,
        value=int(st.session_state["ed_year"] or 2000)
    )

    if st.button("✨ AI Mélykivonat & Mérleg generálása (2 lépcsős teológiai elemzés)", type="primary"):
        if not st.session_state["ed_author"].strip() or not st.session_state["ed_title"].strip():
            st.error("Előbb add meg a Szerző nevét és a Könyv címét!")
        else:
            with st.spinner("1/2: Részletes, érvelésközpontú Mélykivonat felépítése... → 2/2: Teológiai Mérleg és Bibliai alapozás levezetése... (kb. 15-25 mp)"):
                res = generate_structured_book_analysis(
                    author=st.session_state["ed_author"].strip(),
                    title=st.session_state["ed_title"].strip(),
                    tradition=st.session_state["ed_tradition"].strip() or "Klasszikus Keresztény",
                    existing_kivonat=st.session_state["ed_kivonat"]
                )
                st.session_state["ed_kivonat"] = res["kivonat"]
                if res["peldak"]:
                    st.session_state["ed_peldak"] = res["peldak"]
                if res["biblia"]:
                    st.session_state["ed_biblia_sec"] = res["biblia"]
                if res["merleg"]:
                    st.session_state["ed_merleg"] = res["merleg"]
                if res["topics"] and not st.session_state["ed_topics"].strip():
                    st.session_state["ed_topics"] = res["topics"]
                if res["bible_anchors"] and not st.session_state["ed_bible"].strip():
                    st.session_state["ed_bible"] = res["bible_anchors"]

                # Ha nincs még fájl ID, generálunk egyet automatikusan
                if not st.session_state["ed_file_id"].strip():
                    raw_slug = f"{st.session_state['ed_author'].split()[-1]}_{st.session_state['ed_title'][:25]}".lower()
                    repl = {'á': 'a', 'é': 'e', 'í': 'i', 'ó': 'o', 'ö': 'o', 'ő': 'o', 'ú': 'u', 'ü': 'u', 'ű': 'u', ' ': '_'}
                    for k, v in repl.items():
                        raw_slug = raw_slug.replace(k, v)
                    st.session_state["ed_file_id"] = re.sub(r'[^a-z0-9_]', '', raw_slug)

            st.success("✅ Az AI elemzés elkészült! Görgess lejjebb, ellenőrizd a szövegeket, és kattints a Mentés gombra.")
            st.rerun()

    st.markdown("---")
    st.subheader("2. Lépés: Tartalom ellenőrzése és mentése")

    with st.form("save_book_form"):
        topics_str = st.text_input("Témakörök (vesszővel elválasztva):", value=st.session_state["ed_topics"])
        bible_str = st.text_input("Kulcs igehelyek (vesszővel elválasztva):", value=st.session_state["ed_bible"])

        kivonat_txt = st.text_area("1. Mélykivonat (#### alfejezetekkel lenyitható blokkokként jelenik meg):", value=st.session_state["ed_kivonat"], height=320)
        peldak_txt = st.text_area("2. Alapító Példák & Élettapasztalatok:", value=st.session_state["ed_peldak"], height=160)
        biblia_txt = st.text_area("3. Bibliai alapozás és exegézis:", value=st.session_state["ed_biblia_sec"], height=180)
        merleg_txt = st.text_area("4. Teológiai Mérleg (Erősségek és Kritikai pontok):", value=st.session_state["ed_merleg"], height=240)

        save_btn = st.form_submit_button("💾 Könyv mentése / felülírása a könyvtárban")

        if save_btn:
            f_id = st.session_state["ed_file_id"].strip()
            auth = st.session_state["ed_author"].strip()
            tit = st.session_state["ed_title"].strip()
            trad = st.session_state["ed_tradition"].strip()
            yr = st.session_state["ed_year"]

            if not f_id or not auth or not tit:
                st.error("A fájl azonosító, a szerző és a cím megadása kötelező!")
            else:
                clean_id = re.sub(r'[^a-zA-Z0-9_]', '', f_id.lower())
                topics_list = [t.strip() for t in topics_str.split(",") if t.strip()]
                bible_list = [b.strip() for b in bible_str.split(",") if b.strip()]

                target_path = save_book_markdown(
                    clean_id, tit, auth, trad, yr,
                    topics_list, bible_list,
                    kivonat_txt, peldak_txt, biblia_txt, merleg_txt
                )
                # Frissítjük a session state-et is
                st.session_state["ed_topics"] = topics_str
                st.session_state["ed_bible"] = bible_str
                st.session_state["ed_kivonat"] = kivonat_txt
                st.session_state["ed_peldak"] = peldak_txt
                st.session_state["ed_biblia_sec"] = biblia_txt
                st.session_state["ed_merleg"] = merleg_txt

                st.success(f"Sikeresen elmentve: `{target_path}`! (Ne felejtsd el szinkronizálni a GitHub repóddal, ha Streamlit Cloudon futtatod!)")
