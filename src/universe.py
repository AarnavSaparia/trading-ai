"""Build the list of all NSE + BSE equity shares.

NSE: the official equity list (EQUITY_L.csv).
BSE: the latest BSE equity bhavcopy (end-of-day file); shares whose ISIN is not on NSE are added as BSE-only.
Output: data/universe.csv with columns ticker, symbol, exchange, isin, name
"""
import io, datetime as dt
import pandas as pd
import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "*/*"}
NSE_LIST_URL = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
BSE_BHAV_URL = "https://www.bseindia.com/download/BhavCopy/Equity/BhavCopy_BSE_CM_0_0_0_{d}_F_0000.CSV"


def _get(url, timeout=30):
    r = requests.get(url, headers=HEADERS, timeout=timeout)
    r.raise_for_status()
    return r.text


def parse_nse(text, series):
    df = pd.read_csv(io.StringIO(text))
    df.columns = [c.strip().upper() for c in df.columns]
    df["SERIES"] = df["SERIES"].astype(str).str.strip()
    df = df[df["SERIES"].isin(series)]
    out = pd.DataFrame({
        "symbol": df["SYMBOL"].astype(str).str.strip(),
        "exchange": "NSE",
        "isin": df["ISIN NUMBER"].astype(str).str.strip(),
        "name": df["NAME OF COMPANY"].astype(str).str.strip(),
    })
    out["ticker"] = out["symbol"] + ".NS"
    return out


def parse_bse(text):
    df = pd.read_csv(io.StringIO(text))
    df.columns = [c.strip() for c in df.columns]
    if "FinInstrmTp" in df.columns:                       # new (2024+) common format
        df = df[df["FinInstrmTp"].astype(str).str.strip().isin(["STK"])]
        code, isin, name = df["FinInstrmId"], df["ISIN"], df.get("FinInstrmNm", df["TckrSymb"])
        sym = df["TckrSymb"]
    else:                                                  # older format
        code, isin, name, sym = df["SC_CODE"], df["ISIN_CODE"], df["SC_NAME"], df["SC_NAME"]
    out = pd.DataFrame({"symbol": sym.astype(str).str.strip(), "exchange": "BSE",
                        "isin": isin.astype(str).str.strip(), "name": name.astype(str).str.strip(),
                        "code": code.astype(str).str.strip()})
    out["ticker"] = out["code"] + ".BO"
    return out.drop(columns="code")


def latest_bse_bhavcopy(max_back=10):
    """Most recent BSE bhavcopy that is a real CSV (on holidays BSE may return an HTML page)."""
    day = dt.date.today()
    for _ in range(max_back):
        try:
            text = _get(BSE_BHAV_URL.format(d=day.strftime("%Y%m%d")))
            if len(parse_bse(text)) > 100:
                return text
        except Exception:
            pass
        day -= dt.timedelta(days=1)
    raise RuntimeError("Could not download a BSE bhavcopy from the last %d days" % max_back)


def build_universe(cfg, out_path="data/universe.csv"):
    u = cfg["universe"]
    parts = []
    nse = pd.DataFrame(columns=["ticker", "symbol", "exchange", "isin", "name"])
    if u.get("include_nse", True):
        nse = parse_nse(_get(NSE_LIST_URL), u["nse_series"]); parts.append(nse)
        print("NSE shares:", len(nse))
    if u.get("include_bse_only", True):
        try:
            bse = parse_bse(latest_bse_bhavcopy())
            bse_only = bse[~bse["isin"].isin(set(nse["isin"]))]
            parts.append(bse_only)
            print("BSE-only shares:", len(bse_only))
        except Exception as e:
            print("WARNING: BSE list not available, continuing with NSE only:", e)
    uni = pd.concat(parts, ignore_index=True).drop_duplicates("ticker")
    uni[["ticker", "symbol", "exchange", "isin", "name"]].to_csv(out_path, index=False)
    print("Universe saved:", len(uni), "shares ->", out_path)
    return uni
