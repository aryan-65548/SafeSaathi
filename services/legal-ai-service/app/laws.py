"""
The laws the assistant may cite. Nothing here is written from memory: `content`
is the wording of the Act (shortened only where marked "..."), `summary` is our
plain-language version, and `asks` are ways people describe the problem.
Search matches against the last two.

The Bharatiya Nyaya Sanhita (BNS) and Bharatiya Nagarik Suraksha Sanhita (BNSS)
apply to offences from 1 July 2024. `formerly` gives the older section, which
still covers offences before that date. Checked against the Acts in December 2026.
"""

BNS = "Bharatiya Nyaya Sanhita, 2023"
BNSS = "Bharatiya Nagarik Suraksha Sanhita, 2023"
IT_ACT = "Information Technology Act, 2000"
POSH = "Sexual Harassment of Women at Workplace (Prevention, Prohibition and Redressal) Act, 2013"
DV_ACT = "Protection of Women from Domestic Violence Act, 2005"

LAWS = [
    {
        "section_code": "Section 64 BNS",
        "formerly": "Section 376 IPC",
        "title": "Rape",
        "summary": "Rape or forced sex without consent. At least 10 years in prison, up to life. Hospitals must treat the survivor for free, and a woman officer must record the complaint.",
        "asks": [
            "I was raped",
            "he forced me to have sex",
        ],
        "content": "Whoever, except in the cases provided for in sub-section (2), commits rape, shall be punished with rigorous imprisonment of either description for a term which shall not be less than ten years, but which may extend to imprisonment for life, and shall also be liable to fine.",
        "source": BNS,
        "category": "Sexual Assault",
    },
    {
        "section_code": "Section 74 BNS",
        "formerly": "Section 354 IPC",
        "title": "Assault or criminal force to a woman with intent to outrage her modesty",
        "summary": "Groping, grabbing, touching or molesting a woman without consent, for example on a bus or in a crowd. 1 to 5 years in prison and a fine.",
        "asks": [
            "he groped me in a crowd",
            "someone touched my body without permission",
        ],
        "content": "Whoever assaults or uses criminal force to any woman, intending to outrage or knowing it to be likely that he will thereby outrage her modesty, shall be punished with imprisonment of either description for a term which shall not be less than one year but which may extend to five years, and shall also be liable to fine.",
        "source": BNS,
        "category": "Sexual Assault",
    },
    {
        "section_code": "Section 75 BNS",
        "formerly": "Section 354A IPC",
        "title": "Sexual harassment",
        "summary": "Unwelcome sexual advances, asking for sexual favours, showing porn against her will, or making sexual comments. Up to 3 years in prison, or up to 1 year for sexual comments, or a fine, or both.",
        "asks": [
            "he asks me for sexual favours",
            "he makes sexual comments about my body",
        ],
        "content": "A man committing any of the following acts: (i) physical contact and advances involving unwelcome and explicit sexual overtures; or (ii) a demand or request for sexual favours; or (iii) showing pornography against the will of a woman; or (iv) making sexually coloured remarks, shall be guilty of the offence of sexual harassment. ... clause (i) or clause (ii) or clause (iii) ... rigorous imprisonment for a term which may extend to three years, or with fine, or with both. ... clause (iv) ... imprisonment of either description for a term which may extend to one year, or with fine, or with both.",
        "source": BNS,
        "category": "Sexual Harassment",
    },
    {
        "section_code": "Section 76 BNS",
        "formerly": "Section 354B IPC",
        "title": "Assault or criminal force to a woman with intent to disrobe",
        "summary": "Tearing off, pulling at or removing a woman's clothes by force. 3 to 7 years in prison and a fine.",
        "asks": [
            "he tore my clothes",
        ],
        "content": "Whoever assaults or uses criminal force to any woman or abets such act with the intention of disrobing or compelling her to be naked, shall be punished with imprisonment of either description for a term which shall not be less than three years but which may extend to seven years, and shall also be liable to fine.",
        "source": BNS,
        "category": "Sexual Assault",
    },
    {
        "section_code": "Section 77 BNS",
        "formerly": "Section 354C IPC",
        "title": "Voyeurism",
        "summary": "Secretly watching, photographing or filming a woman in a private act, such as with a hidden camera in a changing room, or sharing such images. 1 to 3 years in prison and a fine; 3 to 7 years for a repeat offence.",
        "asks": [
            "someone secretly recorded me while I was changing",
            "hidden camera in a hotel bathroom",
        ],
        "content": "Whoever watches, or captures the image of a woman engaging in a private act in circumstances where she would usually have the expectation of not being observed either by the perpetrator or by any other person at the behest of the perpetrator or disseminates such image shall be punished on first conviction with imprisonment of either description for a term which shall not be less than one year, but which may extend to three years, and shall also be liable to fine, and be punished on a second or subsequent conviction, with imprisonment of either description for a term which shall not be less than three years, but which may extend to seven years, and shall also be liable to fine.",
        "source": BNS,
        "category": "Voyeurism",
    },
    {
        "section_code": "Section 78 BNS",
        "formerly": "Section 354D IPC",
        "title": "Stalking",
        "summary": "Following a woman, repeatedly contacting her after she has shown she is not interested, or monitoring her internet, messages or email. Up to 3 years in prison and a fine; up to 5 years for a repeat offence.",
        "asks": [
            "someone is stalking me",
            "he keeps calling and texting me after I said no",
            "he is tracking my phone and messages",
        ],
        "content": "Any man who (i) follows a woman and contacts, or attempts to contact such woman to foster personal interaction repeatedly despite a clear indication of disinterest by such woman; or (ii) monitors the use by a woman of the internet, e-mail or any other form of electronic communication, commits the offence of stalking ... shall be punished on first conviction with imprisonment of either description for a term which may extend to three years, and shall also be liable to fine; and be punished on a second or subsequent conviction, with imprisonment of either description for a term which may extend to five years, and shall also be liable to fine.",
        "source": BNS,
        "category": "Stalking",
    },
    {
        "section_code": "Section 79 BNS",
        "formerly": "Section 509 IPC",
        "title": "Word, gesture or act intended to insult the modesty of a woman",
        "summary": "Eve-teasing: catcalling, whistling, lewd comments, songs or gestures at a woman, or intruding on her privacy. Up to 3 years in prison and a fine.",
        "asks": [
            "men catcall me on the street",
            "eve teasing on the road",
        ],
        "content": "Whoever, intending to insult the modesty of any woman, utters any words, makes any sound or gesture, or exhibits any object in any form, intending that such word or sound shall be heard, or that such gesture or object shall be seen, by such woman, or intrudes upon the privacy of such woman, shall be punished with simple imprisonment for a term which may extend to three years, and also with fine.",
        "source": BNS,
        "category": "Verbal Harassment / Eve-Teasing",
    },
    {
        "section_code": "Section 85 BNS",
        "formerly": "Section 498A IPC",
        "title": "Cruelty by husband or his relatives",
        "summary": "A husband or in-laws abusing a wife physically or mentally, or harassing her for dowry or money. Up to 3 years in prison and a fine.",
        "asks": [
            "my husband beats me",
            "my in-laws harass me for dowry",
        ],
        "content": "Whoever, being the husband or the relative of the husband of a woman, subjects such woman to cruelty shall be punished with imprisonment for a term which may extend to three years and shall also be liable to fine.",
        "source": BNS,
        "category": "Domestic Violence",
    },
    {
        "section_code": "Section 115 BNS",
        "formerly": "Section 323 IPC",
        "title": "Voluntarily causing hurt",
        "summary": "Hitting, slapping, beating, punching or otherwise physically hurting someone. Up to 1 year in prison, or a fine of up to ₹10,000, or both.",
        "asks": [
            "someone beat me up",
            "he punched me in the face",
        ],
        "content": "Whoever, except in the case provided for by sub-section (1) of section 122 voluntarily causes hurt, shall be punished with imprisonment of either description for a term which may extend to one year, or with fine which may extend to ten thousand rupees, or with both.",
        "source": BNS,
        "category": "Physical Assault",
    },
    {
        "section_code": "Section 124 BNS",
        "formerly": "Sections 326A and 326B IPC",
        "title": "Acid attack",
        "summary": "Throwing acid on someone and causing injury. At least 10 years in prison, up to life, and a fine paid to the victim. Trying to throw acid is also an offence.",
        "asks": [
            "he threw acid at her",
        ],
        "content": "Whoever causes permanent or partial damage or deformity to, or burns or maims or disfigures or disables, any part or parts of the body of a person or causes grievous hurt by throwing acid on or by administering acid to that person ... shall be punished with imprisonment of either description for a term which shall not be less than ten years but which may extend to imprisonment for life, and with fine ... Provided further that any fine imposed under this sub-section shall be paid to the victim.",
        "source": BNS,
        "category": "Physical Assault",
    },
    {
        "section_code": "Section 126 BNS",
        "formerly": "Section 341 IPC",
        "title": "Wrongful restraint",
        "summary": "Blocking someone's way and stopping them from going where they have a right to go. Up to 1 month in prison, or a fine of up to ₹5,000, or both.",
        "asks": [
            "he stood in my way and would not let me go",
        ],
        "content": "Whoever wrongfully restrains any person shall be punished with simple imprisonment for a term which may extend to one month, or with fine which may extend to five thousand rupees, or with both.",
        "source": BNS,
        "category": "Wrongful Restraint",
    },
    {
        "section_code": "Section 127 BNS",
        "formerly": "Section 342 IPC",
        "title": "Wrongful confinement",
        "summary": "Locking someone in a room or house, or not letting them leave a place. Up to 1 year in prison, or a fine of up to ₹5,000, or both; more if it lasts for days.",
        "asks": [
            "he locked me in the house and won't let me out",
        ],
        "content": "Whoever wrongfully confines any person shall be punished with imprisonment of either description for a term which may extend to one year, or with fine which may extend to five thousand rupees, or with both.",
        "source": BNS,
        "category": "Wrongful Restraint",
    },
    {
        "section_code": "Section 308 BNS",
        "formerly": "Sections 383 and 384 IPC",
        "title": "Extortion",
        "summary": "Blackmail or sextortion: demanding money by threatening someone, for example to leak their photos or videos. Up to 7 years in prison, or a fine, or both.",
        "asks": [
            "he is blackmailing me for money with my photos",
        ],
        "content": "Whoever intentionally puts any person in fear of any injury to that person, or to any other, and thereby dishonestly induces the person so put in fear to deliver to any person any property, or valuable security ... commits extortion. ... Whoever commits extortion shall be punished with imprisonment of either description for a term which may extend to seven years, or with fine, or with both.",
        "source": BNS,
        "category": "Threats and Blackmail",
    },
    {
        "section_code": "Section 351 BNS",
        "formerly": "Sections 503, 506 and 507 IPC",
        "title": "Criminal intimidation",
        "summary": "Threatening to kill or hurt someone or their family, or to ruin their reputation, including anonymous threats. Up to 2 years in prison, or a fine, or both; up to 7 years for threats of death or serious injury.",
        "asks": [
            "he threatened to kill me",
            "he is threatening my family",
        ],
        "content": "Whoever threatens another by any means, with any injury to his person, reputation or property, or to the person or reputation of any one in whom that person is interested, with intent to cause alarm to that person ... commits criminal intimidation. ... imprisonment of either description for a term which may extend to two years, or with fine, or with both. ... by threatening to cause death or grievous hurt ... or to impute unchastity to a woman ... imprisonment of either description for a term which may extend to seven years, or with fine, or with both.",
        "source": BNS,
        "category": "Threats and Blackmail",
    },
    {
        "section_code": "Section 173 BNSS",
        "formerly": "Section 154 CrPC",
        "title": "Filing an FIR with the police",
        "summary": "How to file an FIR or police complaint. Any police station must take it, wherever the crime happened (Zero FIR). It can be sent electronically and signed within 3 days (e-FIR). A woman officer records sexual offences and stalking. You get a free copy. If the police refuse, write to the Superintendent of Police, then apply to the Magistrate.",
        "asks": [
            "how do I file an FIR",
            "the police will not take my complaint",
        ],
        "content": "Every information relating to the commission of a cognizable offence, irrespective of the area where the offence is committed, may be given orally or by electronic communication to an officer in charge of a police station ... by electronic communication, it shall be taken on record by him on being signed within three days by the person giving it ... A copy of the information as recorded under sub-section (1) shall be given forthwith, free of cost, to the informant or the victim. ... Any person aggrieved by a refusal on the part of an officer in charge of a police station to record the information ... may send the substance of such information, in writing and by post, to the Superintendent of Police concerned ... failing which such aggrieved person may make an application to the Magistrate.",
        "source": BNSS,
        "category": "Police Procedure",
    },
    {
        "section_code": "Section 184 BNSS",
        "formerly": "Section 164A CrPC",
        "title": "Medical examination of a rape survivor",
        "summary": "The medical examination after rape needs the woman's consent. She must be sent to a doctor within 24 hours of the police receiving the information.",
        "asks": [
            "what happens in the medical test after rape",
        ],
        "content": "... such examination shall be conducted by a registered medical practitioner employed in a hospital run by the Government or a local authority and in the absence of such a practitioner, by any other registered medical practitioner, with the consent of such woman or of a person competent to give such consent on her behalf and such woman shall be sent to such registered medical practitioner within twenty-four hours from the time of receiving the information relating to the commission of such offence.",
        "source": BNSS,
        "category": "Medical Help",
    },
    {
        "section_code": "Section 397 BNSS",
        "formerly": "Section 357C CrPC",
        "title": "Free hospital treatment for survivors",
        "summary": "Every hospital, public or private, must immediately give free first aid or medical treatment to survivors of rape or an acid attack.",
        "asks": [
            "is hospital treatment free after rape or an acid attack",
        ],
        "content": "All hospitals, public or private, whether run by the Central Government, the State Government, local bodies or any other person, shall immediately, provide the first-aid or medical treatment, free of cost, to the victims of any offence covered under section 64, section 65, section 66, section 67, section 68, section 70, section 71 or sub-section (1) of section 124 of the Bharatiya Nyaya Sanhita, 2023 ...",
        "source": BNSS,
        "category": "Medical Help",
    },
    {
        "section_code": "Section 66D IT Act",
        "title": "Cheating by pretending to be someone else online",
        "summary": "A fake profile or fake account used to cheat people by impersonating someone. Up to 3 years in prison and a fine of up to ₹1 lakh.",
        "asks": [
            "someone is pretending to be me on Facebook",
            "fake profile with my name and photo",
        ],
        "content": "Whoever, by means of any communication device or computer resource cheats by personation, shall be punished with imprisonment of either description for a term which may extend to three years and shall also be liable to fine which may extend to one lakh rupees.",
        "source": IT_ACT,
        "category": "Cyber Crime",
    },
    {
        "section_code": "Section 66E IT Act",
        "title": "Violation of privacy through private images",
        "summary": "Taking or sharing an image of someone's private parts without consent, whatever their gender. Up to 3 years in prison, or a fine of up to ₹2 lakh, or both.",
        "asks": [
            "he shared a private picture of my body without asking",
        ],
        "content": "Whoever, intentionally or knowingly captures, publishes or transmits the image of a private area of any person without his or her consent, under circumstances violating the privacy of that person, shall be punished with imprisonment which may extend to three years or with fine not exceeding two lakh rupees, or with both.",
        "source": IT_ACT,
        "category": "Cyber Crime",
    },
    {
        "section_code": "Section 67 IT Act",
        "title": "Sending or publishing obscene material online",
        "summary": "Sending or posting obscene photos, videos or messages online. Up to 3 years in prison and a fine of up to ₹5 lakh; more for a repeat offence.",
        "asks": [
            "he sends me vulgar photos and videos",
        ],
        "content": "Whoever publishes or transmits or causes to be published or transmitted in the electronic form, any material which is lascivious or appeals to the prurient interest ... shall be punished on first conviction with imprisonment of either description for a term which may extend to three years and with fine which may extend to five lakh rupees and in the event of second or subsequent conviction with imprisonment of either description for a term which may extend to five years and also with fine which may extend to ten lakh rupees.",
        "source": IT_ACT,
        "category": "Cyber Crime",
    },
    {
        "section_code": "Section 67A IT Act",
        "title": "Sharing sexually explicit material online",
        "summary": "Posting or sharing nude or sex photos and videos online, including intimate images leaked by an ex (revenge porn). Up to 5 years in prison and a fine of up to ₹10 lakh; more for a repeat offence.",
        "asks": [
            "my ex leaked my nude photos",
        ],
        "content": "Whoever publishes or transmits or causes to be published or transmitted in the electronic form any material which contains sexually explicit act or conduct shall be punished on first conviction with imprisonment of either description for a term which may extend to five years and with fine which may extend to ten lakh rupees and in the event of second or subsequent conviction with imprisonment of either description for a term which may extend to seven years and also with fine which may extend to ten lakh rupees.",
        "source": IT_ACT,
        "category": "Cyber Crime",
    },
    {
        "section_code": "Section 6 POSH Act",
        "title": "Local Committee for workplace complaints",
        "summary": "Where to complain about sexual harassment at work if the workplace has fewer than 10 workers and so no Internal Committee, or if the complaint is against the employer or boss who owns it: the district's Local Committee.",
        "asks": [
            "my workplace has no complaints committee",
            "the owner of a small shop harasses his employee",
        ],
        "content": "Every District Officer shall constitute in the district concerned, a committee ... to receive complaints of sexual harassment from establishments where the Internal ... Committee has not been constituted due to having less than ten workers or if the complaint is against the employer himself.",
        "source": POSH,
        "category": "Workplace Safety",
    },
    {
        "section_code": "Section 9 POSH Act",
        "title": "Complaint of sexual harassment at the workplace",
        "summary": "Sexual harassment at work or office by a boss, manager or colleague: give a written complaint to the Internal Committee within 3 months of the last incident. The Committee can allow up to 3 more months, and must help if you can't write it yourself.",
        "asks": [
            "my boss is sexually harassing me at the office",
            "a colleague behaves badly with me at work",
        ],
        "content": "Any aggrieved woman may make, in writing, a complaint of sexual harassment at workplace to the Internal Committee if so constituted, or the Local Committee, in case it is not so constituted, within a period of three months from the date of incident and in case of a series of incidents, within a period of three months from the date of last incident ... Provided further that the Internal Committee or, as the case may be, the Local Committee may, for the reasons to be recorded in writing, extend the time limit not exceeding three months ...",
        "source": POSH,
        "category": "Workplace Safety",
    },
    {
        "section_code": "Section 12 DV Act",
        "title": "Asking a Magistrate for help against domestic violence",
        "summary": "A woman facing violence or abuse at home, or anyone on her behalf, can apply to a Magistrate for protection, a place to live, money or compensation.",
        "asks": [
            "how do I get help for domestic violence",
        ],
        "content": "An aggrieved person or a Protection Officer or any other person on behalf of the aggrieved person may present an application to the Magistrate seeking one or more reliefs under this Act ...",
        "source": DV_ACT,
        "category": "Domestic Violence",
    },
    {
        "section_code": "Section 18 DV Act",
        "title": "Protection order",
        "summary": "A court order that bans an abusive husband, partner or relative from committing violence, contacting the woman, or entering her workplace.",
        "asks": [
            "can I get a court order to keep my husband away",
        ],
        "content": "The Magistrate may ... on being prima facie satisfied that domestic violence has taken place or is likely to take place, pass a protection order in favour of the aggrieved person and prohibit the respondent from (a) committing any act of domestic violence; ... (c) entering the place of employment of the aggrieved person ...; (d) attempting to communicate in any form, whatsoever, with the aggrieved person ...",
        "source": DV_ACT,
        "category": "Domestic Violence",
    },
    {
        "section_code": "Section 19 DV Act",
        "title": "Residence order",
        "summary": "A husband or in-laws can be stopped from throwing a woman out of the shared home, or be ordered to leave it, even if she does not own it.",
        "asks": [
            "my husband is forcing me out of our house",
        ],
        "content": "... the Magistrate may, on being satisfied that domestic violence has taken place, pass a residence order (a) restraining the respondent from dispossessing or in any other manner disturbing the possession of the aggrieved person from the shared household, whether or not the respondent has a legal or equitable interest in the shared household; (b) directing the respondent to remove himself from the shared household; ...",
        "source": DV_ACT,
        "category": "Domestic Violence",
    },
]

# Questions no law here answers. A message closer to these than to any law's
# `asks` gets no citation instead of a wrong one.
OFF_TOPIC = [
    "what is the weather forecast",
    "tell me a joke",
    "write some code for me",
    "give me a recipe for dinner",
    "recommend a restaurant or food near me",
    "which movie or song should I play",
    "who won the match",
    "how do I pay my taxes",
    "how do I apply for an official document or licence",
    "book a train or flight ticket",
    "which product should I buy",
    "my landlord or tenant has a money dispute",
    "problem with a building or parking",
    "solve this maths problem",
    "general knowledge question about a country",
    "help me write a letter or a wish",
    "help me with my homework",
    "how do I lose weight",
]
