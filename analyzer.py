import pandas as pd
import networkx as nx
from pyvis.network import Network
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database import Post, Engagement, Person, Company

class EngagementAnalyzer:
    def __init__(self, db_path='sqlite:///linkedin_analytics.db'):
        self.engine = create_engine(db_path)
        self.Session = sessionmaker(bind=self.engine)

    def calculate_breakthrough_score(self, post_id: str) -> float:
        """
        Generate a Breakthrough Score (0-100) based on:
        - Percentage of users from 2nd and 3rd-degree circles (Weight: 60%)
        - Number of unique companies that never appeared in previous post analyses (Weight: 40%)
        """
        session = self.Session()
        try:
            # 1. Calculate percentage of 2nd/3rd degree connections
            query_degrees = f"""
                SELECT p.connection_degree
                FROM engagements e
                JOIN people p ON e.person_id = p.id
                WHERE e.post_id = '{post_id}'
            """
            df_degrees = pd.read_sql(query_degrees, self.engine)
            
            if df_degrees.empty:
                return 0.0
                
            total_engagers = len(df_degrees)
            out_of_network = len(df_degrees[df_degrees['connection_degree'] > 1])
            network_expansion_ratio = out_of_network / total_engagers
            
            network_score = network_expansion_ratio * 60  # Max 60 points
            
            # 2. Calculate unique companies that never appeared before
            post = session.query(Post).filter_by(id=post_id).first()
            if not post:
                return network_score
                
            # Get distinct company UUIDs for current post
            current_companies_query = f"""
                SELECT DISTINCT c.id
                FROM engagements e
                JOIN people p ON e.person_id = p.id
                JOIN companies c ON p.company_id = c.id
                WHERE e.post_id = '{post_id}'
            """
            current_companies_df = pd.read_sql(current_companies_query, self.engine)
            current_company_ids = current_companies_df['id'].tolist()
            
            # Get distinct company UUIDs for ALL PREVIOUS posts
            previous_companies_query = f"""
                SELECT DISTINCT c.id
                FROM engagements e
                JOIN posts pst ON e.post_id = pst.id
                JOIN people p ON e.person_id = p.id
                JOIN companies c ON p.company_id = c.id
                WHERE pst.posted_at < '{post.posted_at.isoformat()}'
            """
            previous_companies_df = pd.read_sql(previous_companies_query, self.engine)
            previous_company_ids = set(previous_companies_df['id'].tolist())
            
            # Count the difference (how many are strictly new)
            new_companies_count = sum(1 for cid in current_company_ids if cid not in previous_company_ids)
            
            # Normalize company score (assume 5 new companies is a "perfect" score for this metric to get 40 points)
            target_new_companies = 5
            company_score = min((new_companies_count / target_new_companies) * 40, 40)
            
            final_score = network_score + company_score
            return round(final_score, 2)
            
        except Exception as e:
            print(f"Error calculating score: {e}")
            return 0.0
        finally:
            session.close()

    def generate_network_graph(self, post_id: str, output_file='graph.html', filter_new_companies=False, filter_first_time=False):
        """
        Generate an interactive network graph of the post engagements.
        - Graph thickness = how many times a specific person has interacted historically.
        - Option to filter by 'New Companies' and 'First Time Responders'
        """
        session = self.Session()
        try:
            post = session.query(Post).filter_by(id=post_id).first()
            if not post:
                return None
                
            query = f"""
                SELECT e.person_id, p.name as person_name, c.name as company_name, c.id as company_id,
                       e.engagement_type, p.connection_degree, a.name as author_name,
                       a.id as author_id, e.is_first_time
                FROM engagements e
                JOIN people p ON e.person_id = p.id
                LEFT JOIN companies c ON p.company_id = c.id
                JOIN posts pst ON e.post_id = pst.id
                JOIN people a ON pst.author_id = a.id
                WHERE e.post_id = '{post_id}'
            """
            df = pd.read_sql(query, self.engine)
            
            if df.empty:
                return None

            # Count historical interactions per person for edge thickness
            # We count all engagements by each person_id up to now
            person_ids = tuple(df['person_id'].tolist())
            if not person_ids:
                return None
                
            if len(person_ids) == 1:
                person_ids_str = f"('{person_ids[0]}')"
            else:
                person_ids_str = str(person_ids)
                
            hist_query = f"""
                SELECT person_id, COUNT(*) as interaction_count
                FROM engagements
                WHERE person_id IN {person_ids_str}
                GROUP BY person_id
            """
            hist_df = pd.read_sql(hist_query, self.engine)
            hist_map = dict(zip(hist_df['person_id'], hist_df['interaction_count']))

            # Get previous companies for 'New Companies' filtering logic
            prev_comp_query = f"""
                SELECT DISTINCT c.id
                FROM engagements e
                JOIN posts pst ON e.post_id = pst.id
                JOIN people p ON e.person_id = p.id
                JOIN companies c ON p.company_id = c.id
                WHERE pst.posted_at < '{post.posted_at.isoformat()}'
            """
            prev_companies_df = pd.read_sql(prev_comp_query, self.engine)
            prev_company_ids = set(prev_companies_df['id'].tolist())

            G = nx.Graph()
            author_id = df['author_id'].iloc[0]
            author_name = df['author_name'].iloc[0]
            
            G.add_node(author_id, label=author_name, title="Author", color="red", size=30)

            valid_edges_added = False

            for _, row in df.iterrows():
                person_id = row['person_id']
                company_id = row['company_id']
                
                # Filters
                if filter_first_time and not row['is_first_time']:
                    continue
                if filter_new_companies and company_id in prev_company_ids:
                    continue
                    
                person_name = row['person_name']
                company = row['company_name']
                degree = row['connection_degree']
                
                # Color based on degree 
                color = "#4287f5" if degree == 1 else "#34a853" # Blue for 1st, Green for 2nd/3rd
                
                # Title info
                new_comp_str = "Yes" if company_id not in prev_company_ids else "No"
                first_time_str = "Yes" if row['is_first_time'] else "No"
                hist_count = hist_map.get(person_id, 1)
                
                title = (f"Company: {company}\\n"
                         f"Degree: {degree}\\n"
                         f"Total Historical Interactions: {hist_count}\\n"
                         f"New Company: {new_comp_str}\\n"
                         f"First-Time Interactor: {first_time_str}")
                
                G.add_node(person_id, label=person_name, title=title, color=color)
                
                # Edge weight represents historical interactions
                edge_weight = hist_count * 2 # Multiply by 2 simply for visual thickness scaling
                
                G.add_edge(author_id, person_id, value=edge_weight, title=f"Weight: {hist_count} Interactions")
                valid_edges_added = True

            if not valid_edges_added:
                # Return empty graph safely
                pass

            net = Network(height='600px', width='100%', bgcolor='#0e1117', font_color='white')
            net.from_nx(G)
            
            # Add physics layout to spread out varying edge weights nicely
            net.toggle_physics(True)
            net.save_graph(output_file)
            return output_file
            
        finally:
            session.close()

    def get_analytics_summary(self):
        query = """
            SELECT pst.id, pst.search_keyword, count(e.id) as total_engagements
            FROM posts pst
            LEFT JOIN engagements e ON pst.id = e.post_id
            GROUP BY pst.id
        """
        return pd.read_sql(query, self.engine)
