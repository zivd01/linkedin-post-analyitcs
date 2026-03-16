from database import init_db, Person, Company, Post, Engagement
from rapidapi_processor import process_rapidapi_linkedin_data, sample_rapidapi_output
from analyzer import EngagementAnalyzer

def populate_data():
    """
    Main flow: Consumes RapidAPI payload and saves it to the SQLite DB.
    """
    print("Initializing Database...")
    session = init_db()
    
    # Optional: Clear DB for clean run of the mock (comment out for persistent historical data)
    session.query(Engagement).delete()
    session.query(Post).delete()
    session.query(Person).delete()
    session.query(Company).delete()
    session.commit()

    print("Fetching data from RapidAPI Linkedin-API8 (Simulated payload)...")
    
    # Process the imported JSON payload
    imported_post_id = process_rapidapi_linkedin_data(sample_rapidapi_output)
    print(f"Post data stored for ID: {imported_post_id}")
    
    print("Calculating Scores...")
    analyzer = EngagementAnalyzer()
    
    # Calculate Breakthrough Score for the processed post
    score = analyzer.calculate_breakthrough_score(imported_post_id)
    
    # Update score in DB
    post_record = session.query(Post).filter_by(id=imported_post_id).first()
    if post_record:
        post_record.effectiveness_score = score
        session.commit()
        
    print(f"Post {imported_post_id} scored {score}/100 points for Network Expansion/Breakthrough.")
    print("Done! View the Streamlit dashboard to see the new metrics.")

if __name__ == "__main__":
    populate_data()
