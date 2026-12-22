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

# --- PDF GENERÁLÓ (MAGYAR ÉKEZETEKKEZ) ---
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


# --- GEMINI AI KLIENS ÉS GYORSÍTOTT HÍVÁS ---

def get_gemini_client():
    api_key = None
    if "GEMINI_API_KEY" in st.secrets:
        api_key = st.secrets["GEMINI_API_KEY"]
    elif os.environ.get("GEMINI_API_KEY"):
        api_key = os.environ.get("GEMINI_API_KEY")
    return genai.Client(api_key=api_key) if api_key else None
def call_gemini_fast(system_instruction, prompt):
    client = get_gemini_client()
    if not client:
        return "⚠️ Nem található GEMINI_API_KEY a Streamlit Secrets beállításokban."

    # Automatikusan megkeressük az API kulcsodhoz elérhető leggyorsabb Flash modellt
    if "working_gemini_model" not in st.session_state:
        try:
            available = [
                m.name.replace("models/", "")
                for m in client.models.list()
                if "flash" in m.name.lower() and "gemini" in m.name.lower()
            ]
            # Prioritás: lite (leggyorsabb) -> sima flash -> bármelyik elérhető
            lite_models = [m for m in available if "lite" in m.name.lower()]
            if lite_models:
                st.session_state["working_gemini_model"] = lite_models[-1]
            elif available:
                st.session_state["working_gemini_model"] = available[-1]
            else:
                st.session_state["working_gemini_model"] = "gemini-3.5-flash-lite"
        except Exception:
            st.session_state["working_gemini_model"] = "gemini-3.5-flash-lite"

    model_name = st.session_state["working_gemini_model"]

    try:
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.7,
                max_output_tokens=700
            )
        )
        return response.text
    except Exception as e:
        # Ha mégis hiba lenne, töröljük a gyorsítótárazott nevet, hogy legközelebb újra keressen
        st.session_state.pop("working_gemini_model", None)
        return f"⚠️ Hiba történt ({model_name}): {str(e)}"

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
Kivonat: {book['sections'].get('KIVONAT', '')[:2500]}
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
- Ha {opponent_book['author']} már megszólalt előtted, reagálj közvetlenül az ő állításaira és igemagyarázatára (nevezzük nevén, ahol egyetértesz vele, erősítsd meg, ahol pedig tévedést vagy súlyponti eltolódást látsz nála, ott bibliai igékkel szembesítsd!).
- Maradj testvéri, méltóságteljes, de teológiailag határozott és éles.
- Válaszolj magyarul, 2-3 tömör, ütős bekezdésben.

SAJÁT KÖNYVED HÁTTERE:
Kulcsigék: {', '.join(speaker_book.get('bible_anchors', []))}
Kivonat: {speaker_book['sections'].get('KIVONAT', '')[:2000]}
"""
    prompt = f"""
A kerekasztal-vita témája / kérdése: "{topic}"

Eddigi beszélgetés:
{hist_txt if hist_txt else "(Te nyitod meg a vitát ebben a témában!)"}

Most te következel, {speaker_book['author']}!
"""
    return call_gemini_fast(system_instruction, prompt)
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
    return meta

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
        "➕ Új könyv hozzáadása"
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
            st.markdown(book["sections"]["KIVONAT"])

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

        # Kerekasztal beszélgetés megjelenítése
        if st.session_state["rt_history"]:
            st.subheader(f"Téma: {st.session_state['rt_topic_saved']}")
            for idx, msg in enumerate(st.session_state["rt_history"]):
                with st.container(border=True):
                    color = "blue" if b1["author"] in msg["user"] else ("green" if b2["author"] in msg["user"] else "orange")
                    st.markdown(f"**:{color}[{msg['user']}]** • `{msg['stance']}` • *{msg['timestamp']}*")
                    st.markdown(msg["text"])

            # Moderátori közbeszólás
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

            # PDF letöltés a kerekasztal vitához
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
        for b in books:
            searchable = (
                b["title"].lower() + " " +
                b["author"].lower() + " " +
                " ".join(b.get("topics", [])).lower() + " " +
                " ".join(b.get("bible_anchors", [])).lower() + " " +
                b["sections"]["KIVONAT"].lower() + " " +
                b["sections"]["BIBLIA"].lower() + " " +
                b["sections"]["MERLEG"].lower()
            )
            if q in searchable:
                matches.append(b)

        st.subheader(f"Találatok száma: {len(matches)} könyv")
        if not matches:
            st.info("Nincs találat erre a kifejezésre. Próbálj rövidebb szótövet (pl. `Róma` vagy `bűn`).")
        else:
            for b in matches:
                with st.expander(f"📖 {b['author']}: {b['title']} ({b['tradition']})", expanded=True):
                    st.markdown("**Témák:** " + ", ".join([f"`{t}`" for t in b.get("topics", [])]))
                    st.markdown("**Kulcsigék:** " + ", ".join([f"*{v}*" for v in b.get("bible_anchors", [])]))
                    st.markdown("#### Teológiai Mérleg kivonata:")
                    st.markdown(b["sections"]["MERLEG"])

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

# --- 5. NÉZET: ÚJ KÖNYV HOZZÁADÁSA FELÜLETRŐL ---
elif mode == "➕ Új könyv hozzáadása":
    st.title("Új könyvkivonat létrehozása")
    st.write("Itt közvetlenül létrehozhatsz egy új `.md` fájlt a `data/books/` mappában, amelyet aztán GitHubra is feltölthetsz.")

    with st.form("new_book_form"):
        c1, c2 = st.columns(2)
        file_id = c1.text_input("Fájl azonosító (ékezet nélkül, pl. keller_tekozlo_isten):")
        author = c2.text_input("Szerző neve (pl. Tim Keller):")

        c3, c4, c5 = st.columns([2, 2, 1])
        title = c3.text_input("Könyv címe:")
        tradition = c4.text_input("Teológiai irányzat (pl. Református / Presbiteriánus):")
        year = c5.number_input("Megjelenés éve:", min_value=100, max_value=2030, value=2000)

        topics_str = st.text_input("Témakörök (vesszővel elválasztva):", placeholder="Kegyelem, Vallásosság, Megtérés")
        bible_str = st.text_input("Kulcs igehelyek (vesszővel elválasztva):", placeholder="Lukács 15:11-32, Róma 3:21-26")

        kivonat_txt = st.text_area("1. Mélykivonat (Markdown formázás használható):", height=200)
        peldak_txt = st.text_area("2. Alapító Példák & Élettapasztalatok:", height=130)
        biblia_txt = st.text_area("3. Bibliai alapozás és exegézis:", height=150)
        merleg_txt = st.text_area(
            "4. Teológiai Mérleg (Erősségek és Kritikai pontok):",
            height=180,
            value="#### Miben van igazsága? (Erősségek)\n* \n\n#### Hol lehet tévedése vagy súlypont-problémája? (Kritika)\n* "
        )

        save_btn = st.form_submit_button("Könyv mentése a könyvtárba")

        if save_btn:
            if not file_id or not author or not title:
                st.error("A fájl azonosító, a szerző és a cím megadása kötelező!")
            else:
                clean_id = re.sub(r'[^a-zA-Z0-9_]', '', file_id.lower())
                topics_list = [t.strip() for t in topics_str.split(",") if t.strip()]
                bible_list = [b.strip() for b in bible_str.split(",") if b.strip()]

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
                    kivonat_txt,
                    "",
                    "### PELDAK",
                    peldak_txt,
                    "",
                    "### BIBLIA",
                    biblia_txt,
                    "",
                    "### MERLEG",
                    merleg_txt,
                    ""
                ]
                md_content = "\n".join(md_lines)

                target_path = BOOKS_DIR / f"{clean_id}.md"
                with open(target_path, "w", encoding="utf-8") as f:
                    f.write(md_content)
                st.success(f"Sikeresen elmentve: `{target_path}`! Most már kiválaszthatod a Könyvek menüben.")
