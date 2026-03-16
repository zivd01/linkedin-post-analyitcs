import streamlit as st
import pandas as pd
from sqlalchemy import create_engine
import streamlit.components.v1 as components
from analyzer import EngagementAnalyzer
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

try:
    # Load posts
    base_query = """
        SELECT pst.id as post_id, pst.content, pst.search_keyword, 
               pst.posted_at
        FROM posts pst
        ORDER BY pst.posted_at DESC
    """
    
    posts_df = pd.read_sql(base_query, engine)
    
    st.subheader("📝 פוסטים מנותחים")
    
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
