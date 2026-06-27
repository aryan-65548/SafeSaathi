import sys
import os
from sqlalchemy.orm import Session

# Add parent directory to path to allow direct execution
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import engine, SessionLocal
from app.models import Base, LegalDocumentModel

SEED_DOCUMENTS = [
    {
        "section_code": "Section 354 IPC / Section 74 BNS",
        "title": "Assault or criminal force to woman with intent to outrage her modesty",
        "content": "Whoever assaults or uses criminal force to any woman, intending to outrage or knowing it to be likely that he will thereby outrage her modesty, shall be punished with imprisonment of either description for a term which shall not be less than one year but which may extend to five years, and shall also be liable to fine.",
        "source": "Indian Penal Code / Bharatiya Nyaya Sanhita",
        "category": "Assault"
    },
    {
        "section_code": "Section 354A IPC / Section 75 BNS",
        "title": "Sexual harassment and punishment for sexual harassment",
        "content": "A man committing any of the following acts: (i) physical contact and advances involving unwelcome and explicit sexual overtures; or (ii) a demand or request for sexual favours; or (iii) showing pornography against the will of a woman; or (iv) making sexually coloured remarks, shall be guilty of the offence of sexual harassment. Punishment ranges from 1 to 3 years of rigorous imprisonment or fine, or both.",
        "source": "Indian Penal Code / Bharatiya Nyaya Sanhita",
        "category": "Sexual Harassment"
    },
    {
        "section_code": "Section 354C IPC / Section 77 BNS",
        "title": "Voyeurism",
        "content": "Any man who watches or captures the image of a woman engaging in a private act in circumstances where she would usually have the expectation of not being observed, or disseminates such image, shall be punished on first conviction with imprisonment of either description for a term which shall not be less than one year, but which may extend to three years, and shall also be liable to fine. Subsequent convictions carry 3 to 7 years imprisonment.",
        "source": "Indian Penal Code / Bharatiya Nyaya Sanhita",
        "category": "Voyeurism"
    },
    {
        "section_code": "Section 354D IPC / Section 78 BNS",
        "title": "Stalking",
        "content": "Any man who: (i) follows a woman and contacts, or attempts to contact such woman to foster personal interaction repeatedly despite a clear indication of disinterest by such woman; or (ii) monitors the use by a woman of the internet, email or any other form of electronic communication, commits the offence of stalking. Punishment on first conviction is up to 3 years imprisonment and fine; subsequent convictions carry up to 5 years.",
        "source": "Indian Penal Code / Bharatiya Nyaya Sanhita",
        "category": "Stalking"
    },
    {
        "section_code": "Section 509 IPC / Section 79 BNS",
        "title": "Word, gesture or act intended to insult the modesty of a woman",
        "content": "Whoever, intending to insult the modesty of any woman, utters any word, makes any sound or gesture, or exhibits any object, intending that such word or sound shall be heard, or that such gesture or object shall be seen, by such woman, or intrudes upon the privacy of such woman, shall be punished with simple imprisonment for a term which may extend to three years, and also with fine (commonly applied in cases of catcalling or public verbal harassment).",
        "source": "Indian Penal Code / Bharatiya Nyaya Sanhita",
        "category": "Verbal Harassment / Eve-Teasing"
    },
    {
        "section_code": "Section 498A IPC / Section 85 BNS",
        "title": "Husband or relative of husband of a woman subjecting her to cruelty",
        "content": "Whoever, being the husband or the relative of the husband of a woman, subjects such woman to cruelty shall be punished with imprisonment for a term which may extend to three years and shall also be liable to fine. Cruelty includes willful conduct likely to drive the woman to suicide or cause grave injury, or harassment to coerce her or her relatives to meet unlawful property demands.",
        "source": "Indian Penal Code / Bharatiya Nyaya Sanhita",
        "category": "Domestic Violence"
    },
    {
        "section_code": "POSH Act Section 4",
        "title": "Constitution of Internal Complaints Committee (ICC)",
        "content": "Every employer of a workplace shall, by an order in writing, constitute a Committee to be known as the Internal Complaints Committee (ICC). The Committee must be headed by a senior woman employee and include external members from NGOs or legal backgrounds to investigate sexual harassment complaints within the office or workspace.",
        "source": "Prevention of Sexual Harassment (POSH) Act 2013",
        "category": "Workplace Safety"
    },
    {
        "section_code": "POSH Act Section 9",
        "title": "Complaint of sexual harassment at workplace",
        "content": "Any aggrieved woman may make, in writing, a complaint of sexual harassment at workplace to the Internal Committee if so constituted, or the Local Committee, within a period of three months from the date of the incident. If she is unable to write, the committee shall render all reasonable assistance to her to draft the complaint.",
        "source": "Prevention of Sexual Harassment (POSH) Act 2013",
        "category": "Workplace Safety"
    },
    {
        "section_code": "Domestic Violence Act Section 12",
        "title": "Application to the Magistrate for relief",
        "content": "An aggrieved person or a Protection Officer on behalf of the aggrieved person may present an application to the Magistrate seeking one or more reliefs under this Act. The reliefs include protection orders, residence orders, monetary relief, custody orders, or compensation orders.",
        "source": "Protection of Women from Domestic Violence Act 2005",
        "category": "Domestic Violence"
    },
    {
        "section_code": "Section 323 IPC / Section 115 BNS",
        "title": "Punishment for voluntarily causing hurt",
        "content": "Whoever voluntarily causes hurt shall be punished with imprisonment of either description for a term which may extend to one year, or with fine which may extend to one thousand rupees, or with both.",
        "source": "Indian Penal Code / Bharatiya Nyaya Sanhita",
        "category": "Assault"
    },
    {
        "section_code": "Section 341 IPC / Section 126 BNS",
        "title": "Punishment for wrongful restraint",
        "content": "Whoever wrongfully restrains any person shall be punished with simple imprisonment for a term which may extend to one month, or with fine which may extend to five hundred rupees, or with both (blocking someone's path, locking someone in a room, or confining their movement).",
        "source": "Indian Penal Code / Bharatiya Nyaya Sanhita",
        "category": "Wrongful Restraint"
    }
]

def seed_database():
    print("Creating tables if they don't exist...")
    Base.metadata.create_all(bind=engine)
    
    db: Session = SessionLocal()
    try:
        count = db.query(LegalDocumentModel).count()
        if count > 0:
            print(f"Database already contains {count} legal documents. Skipping seeding.")
            return

        print(f"Seeding {len(SEED_DOCUMENTS)} safety legal documents...")
        for doc_data in SEED_DOCUMENTS:
            doc = LegalDocumentModel(**doc_data)
            db.add(doc)
        db.commit()
        print("Database seeded successfully!")
    except Exception as e:
        db.rollback()
        print(f"Failed to seed database: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()
