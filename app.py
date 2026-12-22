import streamlit as st
import yaml
import json
import os
import re
from pathlib import Path
from datetime import datetime
from google import genai
from google.genai import types

# --- KONFIGURÁCIÓ ---
st.set_page_config(
    page_title="Keresztény Teológiai Könyvtár & AI Vita",
    page_icon="📖",
    layout="wide"
)

BOOKS_DIR = Path("data/books")
DEBATES_FILE = Path("data/debates.json")

# --- GEMINI AI KLIENS INICIALIZÁLÁSA ---
def get_gemini_client():
    api_key = None
    if "GEMINI_API_KEY" in st.secrets:
        api_key = st.secrets["GEMINI_API_KEY"]
    elif os.environ.get("GEMINI_API_KEY"):
        api_key = os.environ.get("GEMINI_API_KEY")
    
    if api_key:
        return genai.Client(api_key=api_key)
    return None

def generate_author_reply(book, user_name, stance, user_comment, past_debates):
    """Megszólaltatja az adott könyv szerzőjét a saját logikája és teológiája szerint."""
    client = get_gemini_client()
    if not client:
        return "⚠️ Nem található GEMINI_API_KEY a Streamlit Secrets beállításokban."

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
- Válaszolj magyar nyelven, tömören, lényegretörően és mély teológiai tartalommal (kb. 2-4 bekezdésben).

A KÖNYVED ADATAI ÉS KIVONATA:
Cím: {book['title']}
Irányzat: {book['tradition']}
Kulcsigék: {', '.join(book.get('bible_anchors', []))}
Kivonat:
{book['sections'].get('KIVONAT', '')}
Bibliai alapozás:
{book['sections'].get('BIBLIA', '')}
"""

    prompt = f"""
Korábbi beszélgetés előzményei:
{history_text if history_text else "(Ez a vita első hozzászólása.)"}

Most {user_name} ezt írta ({stance}):
"{user_comment}"

Válaszolj neki {book['author']} szerepében!
"""

    models_to_try = [
        "gemini-3.5-flash-lite",
        "gemini-3.5-flash",
        "gemini-3-flash-preview"
    ]
    last_error = ""
    for model_name in models_to_try:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.7
                )
            )
            return response.text
        except Exception as e:
            last_error = str(e)
            continue

    return f"⚠️ Egyik Gemini modell sem érhető el jelenleg. Utolsó hiba: {last_error}"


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
    ["📚 Könyvek & AI Vita", "⚖️ Szerzők Összevetése", "➕ Új könyv hozzáadása"]
)

st.sidebar.markdown("---")
all_traditions = sorted(list(set(b["tradition"] for b in books)))
selected_tradition = st.sidebar.multiselect("Szűrés irányzatra:", all_traditions, default=all_traditions)
filtered_books = [b for b in books if b["tradition"] in selected_tradition]
# --- 1. NÉZET: KÖNYVEK & AI VITA ---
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
            st.info(f"Tegyél fel kérdést vagy fogalmazz meg kritikát! A rendszer megszólaltatja **{book['author']}** karakterét, aki a saját könyve és bibliai logikája alapján válaszol.")

            with st.form("debate_form", clear_on_submit=True):
                c1, c2 = st.columns([1, 2])
                user_name = c1.text_input("Neved:", value="Olvasó")
                stance = c2.selectbox("Álláspontod jellege:", [
                    "🟡 Súlyponti kritika (Aránytévesztés)",
                    "🔴 Teológiai ellenvetés (Tévedés)",
                    "🟢 Megerősítés (Bibliai igazság)",
                    "🔵 Kérdés / Kiegészítés"
                ])
                comment = st.text_area("Érvelésed vagy kérdésed (érdemes igehelyekre hivatkozni):", height=120)
                ask_ai = st.checkbox(f"🤖 Válaszoljon {book['author']} (AI szimuláció)", value=True)
                submitted = st.form_submit_button("Beküldés")

                if submitted and comment.strip():
                    past = load_debates().get(book["id"], [])
                    save_debate_comment(book["id"], user_name or "Olvasó", stance, comment.strip(), is_ai=False)

                    if ask_ai:
                        with st.spinner(f"{book['author']} éppen átgondolja a válaszaidat a Szentírás fényében..."):
                            ai_reply = generate_author_reply(book, user_name or "Olvasó", stance, comment.strip(), past)
                            save_debate_comment(
                                book["id"],
                                f"🤖 {book['author']} (AI)",
                                "📖 Szerzői válasz",
                                ai_reply,
                                is_ai=True
                            )
                    st.rerun()

            st.markdown("---")
            debates = load_debates().get(book["id"], [])
            if not debates:
                st.caption("Még nem indult el a vita ennél a könyvnél. Írd le az első kérdésedet vagy kritikádat!")
            else:
                # Fordított sorrendben jelenítjük meg a köröket, vagy időrendben, hogy követhető legyen a párbeszéd
                for d in debates:
                    is_ai_msg = d.get("is_ai", False) or d["user"].startswith("🤖")
                    with st.container(border=True):
                        if is_ai_msg:
                            st.markdown(f"**:blue[{d['user']}]** • `{d['stance']}` • *{d['timestamp']}*")
                        else:
                            st.markdown(f"**{d['user']}** • `{d['stance']}` • *{d['timestamp']}*")
                        st.markdown(d["text"])
                if st.button("🗑️ Vita törlése (Újrakezdés)", key=f"clear_{book['id']}"):
                    all_debates = load_debates()
                    all_debates[book["id"]] = []
                    with open(DEBATES_FILE, "w", encoding="utf-8") as f:
                        json.dump(all_debates, f, ensure_ascii=False, indent=2)
                    st.rerun()

# --- 2. NÉZET: SZERZŐK ÖSSZEVETÉSE ---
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

# --- 3. NÉZET: ÚJ KÖNYV HOZZÁADÁSA FELÜLETRŐL ---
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

                md_lines = [
                    "---",
                    f"id: {clean_id}",
                    f'title: "{title}"',
                    f'author: "{author}"',
                    f'tradition: "{tradition}"',
                    f"year: {int(year)}",
                    f"topics: {json.dumps(topics_list, ensure_ascii=False)}",
                    f"bible_anchors: {json.dumps(bible_list, ensure_ascii=False)}",
                    "---",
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
