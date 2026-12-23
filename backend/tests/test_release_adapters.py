"""Provider contracts with local fixtures. No provider requests or credentials."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from backend.app.fama import advisory, api, db, markets, providers
from evaluation import comparison, field_metrics


class Contracts(unittest.TestCase):
    def setUp(self):
        if not db.DEMO or db.URL:
            self.fail("Use fama.py test with the demo configuration.")
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.enterContext(patch.object(db,"HOME",self.home))
        api.bootstrap()

    def test_partner_and_wfp_refresh_independently(self):
        item=dict(commodity="Mature goat",unit="head",state="Kano",market="Dawanau",
                  date=str(db.today()),ngn="73000.50",currency="NGN")
        rejected=[dict(item,currency="USD"),dict(item,unit="kg"),dict(item,date="2099-01-01")]
        feed=json.dumps(dict(observations=[item,*rejected]))
        with patch.object(markets,"DEMO",False), patch.object(markets,"last_attempt",0), \
                patch.object(markets,"FEED","https://example.org/feed"), \
                patch.dict(os.environ,FAMA_PRICE_SOURCE="https://example.org/prices"), \
                patch.object(markets,"wfp_rows",side_effect=TimeoutError()), \
                patch.object(markets,"download",return_value=feed) as mock:
            for _ in range(2):
                summary=markets.sync(True)
                self.assertIn("unavailable",summary["state"])
                self.assertEqual(summary["added"],1)
            with db.database() as conn:
                self.assertEqual(conn.one("SELECT count(*) AS n FROM prices WHERE source='Partner'")["n"],1)
                value=markets.quote(conn,"Mature goat","head","Kano")["price"]
                self.assertEqual(value["ngn"],73000.5)
                self.assertEqual(value["link"],"https://example.org/prices")
            self.assertEqual(mock.call_count,2)
            mock.side_effect=TimeoutError()
            grain=dict(commodity="White maize",unit="kg",state="Kano",market="Dawanau",
                       date=str(db.today()),ngn="580.30")
            with patch.object(markets,"wfp_rows",return_value=[grain]):
                report=markets.sync(True)
            self.assertEqual(report["added"],1)
            self.assertIn("Partner · feed unavailable",report["state"])
            with db.database() as conn:
                value=markets.quote(conn,"White maize","kg","Kano")["price"]
                self.assertEqual(value["source"],"WFP · HDX")
                self.assertEqual(value["ngn"],580.3)
                self.assertEqual(markets.quote(conn,"Mature goat","head","Kano")["price"]["ngn"],73000.5)

    def test_embeddings_and_reranking(self):
        good=dict(data=[dict(index=1,embedding=[.1]*768),dict(index=0,embedding=[.2]*768)])
        invalid=dict(data=[dict(index=0,embedding=[0]*768)])
        rank=dict(results=[dict(index=0,relevance_score=.8)])
        with patch.object(providers,"OPENAI","fixture"), patch.object(providers,"COHERE","fixture"), \
                patch.object(providers,"post",side_effect=[good,invalid,rank]):
            self.assertEqual(json.loads(providers.embeddings(["a","b"])[0])[0],.2)
            with self.assertRaises(ValueError):
                providers.embeddings(["a"])
            self.assertEqual(providers.rerank("question",[dict(body="candidate")]),{0:.8})

    def test_rejects_new_numbers_and_unsafe_quotes(self):
        def make(q,lang,rows):
            return [dict(id=rows[0]["id"],text="Use 300 cm between rows.",quote=rows[0]["body"])]
        with db.database() as conn,patch.object(providers,"generate",side_effect=make):
            msg=advisory.answer(conn,"How far apart should I plant maize rows?","en")
            self.assertEqual(msg["reason"],"citation")
            self.assertEqual(msg["sources"],[])
        with db.database() as conn:
            self.assertIsNone(markets.parse_price(conn,"rice per kg in Kano and Lagos"))

    def test_private_study_tools(self):
        csv=self.home/"cases.csv"
        csv.write_text("case_id,language,question,answerable,reference\nA,en,Plant spacing for maize?,1,Example\n")
        rows=comparison.read_cases(csv)
        with self.assertRaises(SystemExit):
            comparison.collect(rows,self.home/"output",True)
        self.assertFalse((self.home/"output").exists())
        self.assertEqual(field_metrics.distance(["a","b"],["a","c","d"]),2)
        speech=self.home/"voice.csv"
        speech.write_text("language,reference,hypothesis,seconds,completed\nen,a b,a c,3.5,1\n")
        sus=self.home/"survey.csv"
        sus.write_text(",".join("Q"+str(i) for i in range(1,11))+"\n5,1,5,1,5,1,5,1,5,1\n")
        output=StringIO()
        with redirect_stdout(output):
            field_metrics.score(speech,"speech")
            field_metrics.score(sus,"sus")
        self.assertIn("WER 0.5",output.getvalue())
        self.assertIn("mean 100",output.getvalue())
