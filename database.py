import os
from sqlalchemy import create_engine, Column, Integer, String, Float, ForeignKey, DateTime, Boolean
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from datetime import datetime

Base = declarative_base()

class Company(Base):
    __tablename__ = 'companies'
    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    industry = Column(String)

class Person(Base):
    __tablename__ = 'people'
    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    headline = Column(String)
    company_id = Column(String, ForeignKey('companies.id'))
    connection_degree = Column(Integer) # 1, 2, 3 (for 1st, 2nd, 3rd degree)
    
    company = relationship("Company")

class Post(Base):
    __tablename__ = 'posts'
    id = Column(String, primary_key=True)
    author_id = Column(String, ForeignKey('people.id'))
    content = Column(String, nullable=False)
    search_keyword = Column(String)
    posted_at = Column(DateTime, default=datetime.utcnow)
    effectiveness_score = Column(Float, default=0.0)
    
    author = relationship("Person")
    engagements = relationship("Engagement", back_populates="post")

class Engagement(Base):
    __tablename__ = 'engagements'
    id = Column(Integer, primary_key=True, autoincrement=True)
    post_id = Column(String, ForeignKey('posts.id'))
    person_id = Column(String, ForeignKey('people.id'))
    engagement_type = Column(String) # 'LIKE', 'COMMENT', 'SHARE'
    is_first_time = Column(Boolean, default=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    post = relationship("Post", back_populates="engagements")
    person = relationship("Person")

def init_db(db_path='sqlite:///linkedin_analytics.db'):
    engine = create_engine(db_path, echo=False)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    return Session()

if __name__ == "__main__":
    session = init_db()
    print("Database initialized successfully!")
