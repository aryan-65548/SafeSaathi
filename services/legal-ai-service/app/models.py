from sqlalchemy import Column, Integer, String, Text
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

class LegalDocumentModel(Base):
    __tablename__ = "legal_documents"

    id = Column(Integer, primary_key=True, index=True)
    section_code = Column(String(50), nullable=False, unique=True)
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    source = Column(String(100), nullable=False)
    category = Column(String(100), nullable=False)
