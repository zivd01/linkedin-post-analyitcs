import http.client
import json
import os
from dotenv import load_dotenv

load_dotenv()

class LinkedInRapidAPI:
    def __init__(self):
        self.host = "linkedin-api8.p.rapidapi.com"
        # Load from .env file
        self.api_key = os.getenv("RAPIDAPI_KEY", "") 
        self.headers = {
            'x-rapidapi-host': self.host,
            'x-rapidapi-key': self.api_key,
            'Content-Type': "application/json"
        }

    def search_posts(self, keyword: str) -> dict:
        """
        Search for posts containing specific keywords using RapidAPI.
        """
        conn = http.client.HTTPSConnection(self.host)
        
        # Based on the user's provided payload structure
        payload_dict = {
            "keyword": keyword,
            "sortBy": "date_posted",
            "datePosted": "",
            "page": 1,
            "contentType": "",
            "fromMember": [], 
            "fromCompany": [],
            "mentionsMember": [],
            "mentionsOrganization": [],
            "authorIndustry": [],
            "authorCompany": [],
            "authorTitle": ""
        }
        
        payload = json.dumps(payload_dict)
        
        try:
            conn.request("POST", "/search-posts", payload, self.headers)
            res = conn.getresponse()
            data = res.read()
            
            if res.status == 200:
                return json.loads(data.decode("utf-8"))
            else:
                print(f"Error fetching data: {res.status} - {data.decode('utf-8')}")
                return {}
        except Exception as e:
            print(f"Connection error: {e}")
            return {}
        finally:
            conn.close()

    def get_post_details(self, post_urn: str) -> dict:
        """
        Fetch specific post details and comments/engagements.
        (Placeholder for the actual endpoint mapping if different)
        """
        # Note: You would implement the actual /get-post-details endpoint here
        # For now, returning an empty dict as we focus on the search integration
        pass
