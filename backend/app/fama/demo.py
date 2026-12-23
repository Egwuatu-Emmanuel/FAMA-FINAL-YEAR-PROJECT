"""Isolated classroom fixtures. They never enter the live database."""
from datetime import timedelta
from . import markets
from .advisory import ingest
from .db import DEMO, stamp, today

IITA="https://biblio.iita.org/documents/U20BkKamaraMaizeNothomNodev.pdf-0fe7595936d0dfc6f3535474610e8cbe.pdf"
IRRI="https://www.knowledgebank.irri.org/step-by-step-production/growth/pests-and-diseases"
FAO="https://www.fao.org/4/y4893e/y4893e04.htm"
CODEX="https://www.fao.org/input/download/standards/360/cxg_032e.pdf#page=17"
NOTES=[
 ("Planting maize in the Nigerian savannas","IITA","2020",IITA+"#page=17","maize row spacing planting",
  "In the Nigerian savannas, leave 75 cm between maize rows and 50 cm between stands, with two plants at each stand. See printed page 10.",
  "For Nigerian savanna, leave 75 cm between maize rows and 50 cm from one stand to the next. Put two plants for each stand. Check page 10."),
 ("Picking fresh maize","IITA","2020",IITA+"#page=21","maize harvest fresh silk colour",
  "For fresh maize, look for silk that has turned brown. The guide puts this around 50–70 days after planting. See printed page 14.",
  "If na fresh maize you wan harvest, check whether the silk don turn brown. The guide talk say na around 50–70 days after planting. Check page 14."),
 ("Protecting rice in storage","IRRI","Rice Knowledge Bank",IRRI,"rice storage dry bag",
  "Remove dust and chaff from rice before storage. Use a dry, clean store and lift the bags off the floor on pallets.",
  "Clean the rice well. Comot dust and chaff. Make the store dry and clean, then put the bags on pallets above ground."),
 ("Handling tomatoes after harvest","FAO","Manual on fresh produce",FAO,"tomato harvest transport shade",
  "Keep harvested tomatoes in the shade while waiting for transport. When you can choose the time, pick during the cooler part of the morning.",
  "Keep the tomatoes for shade after harvest while you dey wait for transport. If you fit, pluck am early morning when weather still cool."),
 ("Shelter for goats and sheep","FAO / WHO Codex","GL 32-1999 §32",CODEX,"goat sheep housing shelter ventilation water",
  "Plan goat and sheep housing with natural airflow and light. Keep feed and drinking water easy for the animals to reach.",
  "Make fresh air and light enter where your goats and sheep dey stay. Make dem fit reach food and water easily.")
]


def seed(db):
    if not DEMO or db.one("SELECT id FROM users WHERE id='training-admin'"):
        return
    for role in ("admin","expert","farmer"):
        db.run("INSERT INTO users VALUES(?,?,?,?,?)","training-"+role,"demo-"+role,"!",role,stamp())
    for title,publisher,version,link,topic,english,pidgin in NOTES:
        ingest(db,"Practice note · "+title,publisher,version,link,topic,[english],pidgin,True)
    for state,market,offset in [("FCT","Wuse",0),("Kano","Dawanau",-40),("Lagos","Mile 12",65),("Kaduna","Kawo",-25)]:
        for crop,base in [("Maize",720),("Rice",1600),("Tomato",1100),("Yam",940),
                          ("Cassava",520),("Sorghum",690),("Mature goat",87000),("Mature sheep",121000),
                          ("Adult cattle",620000),("Broiler chicken",13500)]:
            livestock=crop in markets.ANIMALS
            for i,delta in enumerate([0,25,14,-16,-8,-24,-55,-41]):
                d=today()-timedelta(days=i*5+1)
                markets.save(db,crop,"head" if livestock else "kg",state,market,
                             base+(delta+offset)*(100 if livestock else 1),d.isoformat(),"Demo sample")
