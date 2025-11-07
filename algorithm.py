# streamlit_algo_trading_app.py
"""
GitHub-ready skeleton for a Streamlit-based algo trading system targeting Indian markets.
This file is a high-level, runnable skeleton showing architecture, components, and example implementations.
**Important:** This repository is educational — do NOT deploy with real money until you complete compliance checks, testing, and obtain broker/API approvals (see README section).

Features included:
- Live market data ingestion (WebSocket/REST) with pluggable providers (TrueData, GlobalDatafeeds, NSE via authorised vendors)
- Broker adapters (Zerodha Kite Connect, Upstox, Angel One) for order execution
- Strategy engine (pluggable strategies, indicator library)
- Backtester (vectorized, event-driven, walk-forward testing)
- Risk manager (pre-trade & post-trade controls, max order size, per-symbol exposure, daily loss limit, kill-switch)
- Auto-exit / emergency cut-off
- Position sizing with multiple algorithms (fixed, Kelly, volatility-adjusted)
- Paper trading mode + live trading mode toggle
- Audit & compliance logging (order tagging, unique order IDs)
- Streamlit UI with trade entry, watchlist, P&L, logs, and one-click trade approval
- Webhooks / Notifications (Telegram, Email, Push)

Dependencies (example):
- python>=3.10
- streamlit
- pandas, numpy
- websocket-client, requests
- ccxt (optional for multi-exchange)
- ta / talib (indicators)
- sqlalchemy (for logging/backtest data)

ENV / Config (example):
- DATA_PROVIDER=truedata
- TRUEDATA_API_KEY=xxx
- BROKER=zerodha
- KITE_API_KEY=xxx
- KITE_API_SECRET=xxx
- KITE_ACCESS_TOKEN=xxx
- MODE=paper (or live)

-----------------------------------------------------------------
# Minimal runnable skeleton (expand each module into separate files in repo)

import streamlit as st
import time
import json
import threading
import pandas as pd
import numpy as np
from typing import Dict, Any

st.set_page_config(page_title='AlgoTrading Dashboard', layout='wide')

# ------------------ Config & Utilities ------------------
@st.cache_data
def load_cfg():
    # load from env or config file
    cfg = {
        'mode': st.secrets.get('MODE','paper'),
        'broker': st.secrets.get('BROKER','zerodha'),
        'data_provider': st.secrets.get('DATA_PROVIDER','truedata')
    }
    return cfg

cfg = load_cfg()

# ------------------ Simple in-memory components ------------------
class MarketDataProvider:
    def __init__(self, provider_name):
        self.provider = provider_name
        self.subs = {}
    def subscribe(self, symbol, callback):
        # stub: in prod connect websocket and call callback on ticks
        self.subs[symbol] = callback
    def simulate_tick(self, symbol, price):
        if symbol in self.subs:
            self.subs[symbol]({'symbol':symbol,'price':price,'ts':time.time()})

class BrokerAdapter:
    def __init__(self, name):
        self.name = name
        self.positions = {}
    def place_order(self, symbol, qty, side, order_type='MARKET'):
        # stub: call real broker API here
        order_id = f"MOCK-{int(time.time()*1000)}"
        # record
        self.positions[symbol] = self.positions.get(symbol,0) + (qty if side=='BUY' else -qty)
        return {'order_id':order_id,'status':'filled','filled_qty':qty}
    def get_positions(self):
        return self.positions

class RiskManager:
    def __init__(self, max_daily_loss_pct=2, max_pos_pct=5):
        self.max_daily_loss_pct = max_daily_loss_pct
        self.max_pos_pct = max_pos_pct
        self.daily_loss = 0
    def pre_trade_check(self, portfolio_value, symbol, qty, price):
        # example checks: size limits, daily loss limit
        notional = qty * price
        if notional > portfolio_value * (self.max_pos_pct/100):
            return False, 'exceeds max pos pct'
        if self.daily_loss > portfolio_value * (self.max_daily_loss_pct/100):
            return False, 'daily loss limit hit'
        return True, 'ok'
    def update_loss(self, amount):
        self.daily_loss += amount

# ------------------ Strategy example (mean reversion) ------------------
class MeanReversionStrategy:
    def __init__(self, lookback=20, z_entry=2, z_exit=0.5):
        self.lookback = lookback
        self.z_entry = z_entry
        self.z_exit = z_exit
        self.hist = {}
    def on_tick(self, tick, broker:BrokerAdapter, risk:RiskManager, portfolio_value=100000):
        s = tick['symbol']
        price = tick['price']
        self.hist.setdefault(s,[]).append(price)
        if len(self.hist[s])<self.lookback: return
        series = pd.Series(self.hist[s][-self.lookback:])
        z = (price - series.mean())/series.std()
        pos = broker.get_positions().get(s,0)
        if z>self.z_entry and pos>0:
            # exit
            allowed,reason=risk.pre_trade_check(portfolio_value,s,abs(pos),price)
            if allowed:
                broker.place_order(s,abs(pos),'SELL')
        elif z<-self.z_entry and pos==0:
            # entry long
            qty = int((portfolio_value*0.01)/price)  # 1% risk allocation example
            allowed,reason=risk.pre_trade_check(portfolio_value,s,qty,price)
            if allowed:
                broker.place_order(s,qty,'BUY')

# ------------------ Instantiate components ------------------
md = MarketDataProvider(cfg['data_provider'])
broker = BrokerAdapter(cfg['broker'])
risk = RiskManager(max_daily_loss_pct=2,max_pos_pct=5)
strategy = MeanReversionStrategy()

# ------------------ UI ------------------
st.sidebar.title('Controls')
mode = st.sidebar.selectbox('Mode', ['paper','live'], index=0)
symbol = st.sidebar.text_input('Symbol','RELIANCE')
start = st.sidebar.button('Start')
stop = st.sidebar.button('Stop')

col1, col2 = st.columns(2)
with col1:
    st.header('Watchlist & Ticks')
    ticks_box = st.empty()
with col2:
    st.header('Positions & P&L')
    pos_box = st.empty()

running = st.session_state.get('running',False)
if start:
    st.session_state['running']=True
    running=True
if stop:
    st.session_state['running']=False
    running=False

# simple background tick simulator
if running:
    for i in range(50):
        price = 2500 + np.random.randn()*10
        tick = {'symbol':symbol,'price':float(price),'ts':time.time()}
        strategy.on_tick(tick,broker,risk,portfolio_value=100000)
        md.simulate_tick(symbol,price)
        ticks_box.write(pd.DataFrame([tick]))
        pos_box.write(broker.get_positions())
        time.sleep(0.1)

st.markdown('---')
st.write('Audit log: (mock)')

# ------------------ Next steps / To build into repo ------------------
# - Replace MarketDataProvider.simulate_tick with websocket client to TrueData/GlobalDatafeeds/NSE
# - Implement BrokerAdapter for Zerodha (kiteconnect), Upstox, AngelOne with order tagging & unique IDs
# - Add persistent storage (Postgres/Timescale) for ticks, orders, trades
# - Implement robust backtester module (vectorized) + walk-forward optimization
# - Add ML model trainer (optional) with feature store + model registry
# - CI/CD, Dockerfile, k8s deployment, static IP requireme
