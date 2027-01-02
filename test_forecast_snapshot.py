import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from airports import AIRPORT_DATABASE
from raw_source import station_key,unpack
from batch_forecast import StationForecast
from independent_forecast import calculate_independent,VERSION,V42_VERSION,V421_VERSION,V43_VERSION,V44_VERSION,V45_VERSION,V46_VERSION,V47_VERSION,V471_VERSION,V472_VERSION,V48_VERSION,V49_VERSION,V491_VERSION,V410_VERSION,V411_VERSION,V412_VERSION
from test_v32 import add_members
from comparison import screen
from forecast_snapshot import encode_row,decode_row,parse_snapshot,exact_packed
from forecast_precompute import build,utc
from test_raw_independence import NOW,CYCLE,CAPTURE,SITE,base_raw,record

def fixture():
    raw=base_raw()
    if VERSION in (V42_VERSION,V421_VERSION,V43_VERSION,V44_VERSION,V45_VERSION,V46_VERSION,V47_VERSION,V471_VERSION,V472_VERSION,V48_VERSION,V49_VERSION,V491_VERSION,V410_VERSION,V411_VERSION,V412_VERSION):add_members(raw,4000,12000)
    return raw

class PrecomputeTest(unittest.TestCase):
    def test_exact_units(self):
        rows,_=calculate_independent(fixture(),SITE,cycle=CYCLE)
        for row in rows:
            packed=encode_row(row)
            for wind in ("m/s","km/h"):
                for cloud in ("m","ft"):
                    self.assertEqual(decode_row(packed,wind,cloud),screen(row,wind,cloud))

    def test_all_sites_and_skip_unchanged(self):
        rows,qc=calculate_independent(fixture(),SITE,cycle=CYCLE)
        run=unpack(record())
        metas={station_key(s["code"],s):(utc(CAPTURE),utc(CYCLE)) for s in AIRPORT_DATABASE.values()}
        results={s["code"]:StationForecast(n,s,run,tuple(rows),qc) for n,s in AIRPORT_DATABASE.items()}
        with TemporaryDirectory() as d,patch("forecast_precompute.metadata",return_value=metas),patch("forecast_precompute.compute_batch",return_value=results) as compute:
            path=Path(d)/"snapshot.json.gz"
            self.assertTrue(build(path,None,NOW))
            obj=parse_snapshot(path.read_bytes())
            self.assertEqual(len(obj["sites"]),45)
            self.assertEqual(sum(bool(s["hours"]) for s in obj["sites"].values()),45)
            self.assertFalse(build(path,None,NOW+timedelta(minutes=15)))
            self.assertEqual(compute.call_count,1)
            self.assertIsNone(exact_packed(obj["sites"]["VVTX"],NOW+timedelta(days=20)))

if __name__=="__main__":unittest.main()
