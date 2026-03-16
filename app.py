import streamlit as st
import pandas as pd
from sqlalchemy import create_engine
import streamlit.components.v1 as components
from analyzer import EngagementAnalyzer
from rapidapi_client import LinkedInRapidAPI
from rapidapi_processor import process_rapidapi_search_results
import os

st.set_page_config(page_title="LinkedIn Post Analytics", layout="wide")

# Initialize Analyzer
db_path = 'sqlite:///linkedin_analytics.db'
analyzer = EngagementAnalyzer(db_path)
engine = create_engine(db_path)

st.title("📊 LinkedIn Post Analytics - Effectiveness & Expansion")
st.markdown("Analyze Network Expansion, First-Time Responders, and New Companies using RapidAPI output.")

# Sidebar Filters
st.sidebar.header("מסננים חכמים (Filters)")

filter_new_companies = st.sidebar.checkbox("הצג רק חברות חדשות (New Companies)", value=False)
filter_first_time = st.sidebar.checkbox("הצג רק אינטראקציות ראשונות (First-Time Responders)", value=False)

st.sidebar.markdown("---")
st.sidebar.subheader("🌍 ייבוא בזמן אמת (RapidAPI)")
env_key = os.getenv("RAPIDAPI_KEY", "")
key_placeholder = "Key Configured ✅" if env_key else "Enter RapidAPI Key"
api_key_input = st.sidebar.text_input("RapidAPI Key", type="password", placeholder=key_placeholder)
fetch_kw = st.sidebar.text_input("מילת מפתח לייבוא (Import Keyword)", "")

if st.sidebar.button("Fetch from LinkedIn"):
    if not fetch_kw:
        st.sidebar.error("יש להזין מילת מפתח לייבוא.")
    else:
        with st.spinner(f"מושך נתונים עבור '{fetch_kw}'..."):
            client = LinkedInRapidAPI()
            if api_key_input:
                client.headers['x-rapidapi-key'] = api_key_input
            
            # API Call
            raw_results = client.search_posts(fetch_kw)
            
            if raw_results:
                num_added = process_rapidapi_search_results(raw_results, fetch_kw)
                st.sidebar.success(f"נמצאו ונוספו {num_added} פוסטים חדשים למסד הנתונים!")
                st.rerun()
            else:
                st.sidebar.error("לא נמצאו תוצאות או שחלה שגיאה בחיבור ל-API.")

try:
    st.sidebar.markdown("---")
    st.sidebar.subheader("חיפוש פוסטים ספציפיים")
    
    with st.sidebar.form(key='search_form'):
        search_kw = st.text_input("חיפוש מילת מפתח (Keyword)", "")
        search_author = st.text_input("חיפוש שם מפרסם (Publisher/Author)", "")
        search_company = st.text_input("חיפוש חברת מפרסם או מגיבים (Company)", "")
        submit_search = st.form_submit_button("חפש")

    # Load posts with dynamic filtering
    base_query = """
        SELECT DISTINCT pst.id as post_id, pst.content, pst.search_keyword, 
               pst.posted_at, a.name as author_name
        FROM posts pst
        LEFT JOIN people a ON pst.author_id = a.id
        LEFT JOIN engagements e ON pst.id = e.post_id
        LEFT JOIN people p_eng ON e.person_id = p_eng.id
        LEFT JOIN companies c_eng ON p_eng.company_id = c_eng.id
        LEFT JOIN companies c_auth ON a.company_id = c_auth.id
        WHERE 1=1
    """
    
    if search_kw:
        base_query += f" AND (pst.search_keyword LIKE '%%{search_kw}%%' OR pst.content LIKE '%%{search_kw}%%')"
    if search_author:
        base_query += f" AND (a.name LIKE '%%{search_author}%%')"
    if search_company:
        base_query += f" AND (c_auth.name LIKE '%%{search_company}%%' OR c_eng.name LIKE '%%{search_company}%%')"
        
    base_query += " ORDER BY pst.posted_at DESC LIMIT 50"
    
    posts_df = pd.read_sql(base_query, engine)
    
    st.subheader(f"📝 פוסטים מנותחים ({len(posts_df)} תוצאות)")
    
    if not posts_df.empty:
        selected_post = st.selectbox("בחר פוסט לניתוח:", posts_df['post_id'].tolist(), format_func=lambda x: f"Post: {x} - {posts_df[posts_df['post_id'] == x]['content'].values[0][:30]}...")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("### Breakthrough Score (0-100)")
            score = analyzer.calculate_breakthrough_score(selected_post)
            st.metric(label="ציון פריצת רשת (מבוסס על מעגלים וחברות חדשות)", value=f"{score}/100")
            
        with col2:
            st.markdown("### סטטיסטיקות מעורבות")
            eng_query = f"""
                SELECT p.name, c.name as company, e.engagement_type, e.is_first_time, p.connection_degree
                FROM engagements e
                JOIN people p ON e.person_id = p.id
                LEFT JOIN companies c ON p.company_id = c.id
                WHERE e.post_id = '{selected_post}'
            """
            eng_df = pd.read_sql(eng_query, engine)
            st.dataframe(eng_df)
            
        st.markdown("### 🕸️ Visual Mapping: הקשרים ההיסטוריים")
        st.markdown("*אדום הווה את כותב הפוסט. עובי הקו מייצג את כמות האינטראקציות ההיסטוריות של האדם.*")
        
        # Pass filters
        graph_file = analyzer.generate_network_graph(selected_post, "post_graph.html", filter_new_companies=filter_new_companies, filter_first_time=filter_first_time)
        
        if graph_file and os.path.exists(graph_file):
            HtmlFile = open(graph_file, 'r', encoding='utf-8')
            source_code = HtmlFile.read() 
            components.html(source_code, height=650)
        else:
            st.warning("לא נמצאו נתונים להצגה בגרף לפי הסינונים שנבחרו.")
            
except Exception as e:
    st.error(f"שגיאה מערכתית: {e}")
    
# Instructions
with st.expander("איך ציון ה-Breakthrough מחושב?"):
    st.write("ציון של 0 עד 100 המורכב מהנוסחה הבאה:")
    st.write("- **60% מהציון:** אחוז המגיבים ממעגל שני ושלישי מתוך כלל המגיבים.")
    st.write("- **40% מהציון:** מספר החברות הייחודיות שהאנשים עובדים בהן ולא הופיעו מעולם בפוסטים קודמים. מקסימום הניקוד מתקבל כאשר מגיעות 5 חברות חדשות.")
