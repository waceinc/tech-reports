import sys, time, json, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import run_e1 as R
it = R.ITEMS[30]  # M01 prod_date (짧은 파이프라인)
t = time.time(); R.job_extract("spark", 0, it); print("ext", round(time.time() - t), flush=True)
