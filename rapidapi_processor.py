import json
import uuid
from datetime import datetime
from database import init_db, Person, Company, Post, Engagement

def process_rapidapi_search_results(json_data: dict, search_keyword: str):
    """
    Parses the response from the /search-posts endpoint based on the requested structure.
    """
    session = init_db()
    posts_added = 0
    
    # Based on the provided sample: data -> items
    # Use 'or {}' to handle cases where 'data' key exists but is null
    data_obj = json_data.get("data") or {}
    results = data_obj.get("items", [])
    
    for item in results:
        post_id = item.get("urn")
        if not post_id: continue
        
        # Check if exists
        existing = session.query(Post).filter_by(id=post_id).first()
        if not existing:
            # Look for Author info
            author_data = item.get("author", {})
            author_id = author_data.get("username") or author_data.get("url", "").split("/")[-1] or "unknown_author"
            
            # Ensure Author Person exists
            person = session.query(Person).filter_by(id=author_id).first()
            if not person:
                person = Person(
                    id=author_id,
                    name=author_data.get("fullName", "Unknown Author"),
                    headline=author_data.get("headline", "")
                )
                session.add(person)
            
            new_post = Post(
                id=post_id,
                author_id=author_id,
                content=item.get("text") or "No content",
                search_keyword=search_keyword,
                posted_at=datetime.utcnow()
            )
            session.add(new_post)
            posts_added += 1
            
    session.commit()
    return posts_added

def process_rapidapi_linkedin_data(json_data: dict, search_keyword: str = "RapidAPI Import"):
    """
    Parses JSON output from RapidAPI Linkedin-API8 (/get-post-details or /get-post-comments).
    Populates Database with Post, Companies, People, and Identifies 'First-Time Interactors'.
    """
    session = init_db()
    
    # We assume 'post_id' exists in the incoming payload or we generate it
    # Format of JSON can vary; this is a generalized representation based on requested metrics.
    post_info = json_data.get("post", {})
    post_id = post_info.get("id", str(uuid.uuid4()))
    author_id = post_info.get("author_id", "my_author_id")
    
    # Create or Get Post
    post = session.query(Post).filter_by(id=post_id).first()
    if not post:
        post = Post(
            id=post_id,
            author_id=author_id,
            content=post_info.get("text", "Imported via RapidAPI"),
            search_keyword=search_keyword,
            posted_at=datetime.utcnow()
        )
        session.add(post)
    
    # Process Comments/Likes (Engagements)
    engagements_list = json_data.get("engagements", [])
    
    for item in engagements_list:
        user_info = item.get("user", {})
        person_id = user_info.get("id", str(uuid.uuid4()))
        company_name = user_info.get("company_name", "Unknown")
        
        # 1. Ensure Company exists
        company = session.query(Company).filter_by(name=company_name).first()
        if not company:
            company = Company(id=str(uuid.uuid4()), name=company_name)
            session.add(company)
            session.commit() # Commit to get ID
            
        # 2. Ensure Person exists
        person = session.query(Person).filter_by(id=person_id).first()
        if not person:
            person = Person(
                id=person_id,
                name=user_info.get("name", "Unknown User"),
                company_id=company.id,
                connection_degree=user_info.get("connection_degree", 2), # Default to out-of-network
                headline=user_info.get("headline", "")
            )
            session.add(person)
        
        # 3. Process Engagement and identify "First-Time Interactor"
        # Cross-reference: did this person interact with any of my posts before?
        past_interactions = session.query(Engagement).filter_by(person_id=person_id).count()
        is_first_time = (past_interactions == 0)
        
        # Avoid duplicate engagements if imported twice
        existing_eng = session.query(Engagement).filter_by(post_id=post_id, person_id=person_id, engagement_type=item.get("type", "COMMENT")).first()
        
        if not existing_eng:
            new_eng = Engagement(
                post_id=post_id,
                person_id=person_id,
                engagement_type=item.get("type", "COMMENT"),
                is_first_time=is_first_time
            )
            session.add(new_eng)

    session.commit()
    return post_id

# Example payload corresponding to RapidAPI output
sample_rapidapi_output = {
    "post": {
        "id": "rapidapi_post_1",
        "author_id": "user_1",
        "text": "Data Engineering is reshaping the future!"
    },
    "engagements": [
        {
            "type": "COMMENT",
            "user": {
                "id": "rapid_user_1",
                "name": "Jane Data",
                "company_name": "NewTech Data Corp",
                "connection_degree": 2,
                "headline": "Lead Data Eng"
            }
        },
        {
            "type": "LIKE",
            "user": {
                "id": "rapid_user_2",
                "name": "Mark Cloud",
                "company_name": "CloudNine",
                "connection_degree": 3,
                "headline": "Cloud Architect"
            }
        },
        {
             "type": "LIKE",
             "user": {
                 "id": "user_2", # Existing mock user
                 "name": "Bob Dvl",
                 "company_name": "DevInc",
                 "connection_degree": 2
             }
        }
    ]
}

if __name__ == "__main__":
    print("Simulating RapidAPI data ingestion...")
    imported_post_id = process_rapidapi_linkedin_data(sample_rapidapi_output)
    print(f"Post '{imported_post_id}' processed successfully.")
    
    # Calculate Breakthrough Score for verification
    analyzer = __import__('analyzer').EngagementAnalyzer()
    score = analyzer.calculate_breakthrough_score(imported_post_id)
    print(f"Breakthrough Score for '{imported_post_id}': {score}/100")
