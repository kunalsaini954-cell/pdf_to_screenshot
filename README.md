# Python Trading Backtester Dashboard

A modern, glassmorphic web dashboard that allows you to write or paste customized trading strategy scripts in **Python**, executes them in a safe sandbox environment, and backtests them on historical stock or index data fetched directly from **Yahoo Finance**.

---

## 🚀 How to Run the Application

The server runs locally on your machine at:
👉 **[http://localhost:8000](http://localhost:8000)**

### Startup Instructions

1. Double-click the launcher script in the project directory:
   `Launch Trading Backtester.bat`
   
2. Alternatively, open your terminal, navigate to this directory, and run:
   ```powershell
   python app.py
   ```
   
3. The dashboard will automatically open in your default browser. Keep the terminal window open to monitor logs and execution.

---

## 💻 How to Use the System

1. **Parameters & Asset Selection (Left Panel)**:
   - Select an asset from the dropdown (e.g. Nifty 50, Bank Nifty, Indian stocks like Reliance/TCS, US stocks like Apple/Tesla, or Crypto like Bitcoin).
   - Select a custom asset by choosing **Custom Symbol** and typing any Yahoo Finance ticker (e.g. `MSFT`, `RELIANCE.NS`, `ETH-USD`).
   - Select a timeframe (`1m`, `5m`, `15m`, `1h`, `1d`) and date range.
   - Input your initial capital and click **Run Backtest**.

2. **Script Editor (Center Panel)**:
   - The editor is pre-loaded with a complete, functional **EMA Crossover strategy** template.
   - You can edit this Python code directly to refine entry/exit thresholds, adjust risk parameters, or write a completely custom logic!
   - The editor includes line numbers and syntax formatting.
   - Click **Reset Template** to revert back to the original moving average crossover script.
   - Click **Re-Run Script** to run the simulator with your edited code.

3. **Performance & Analytics (Right Panel)**:
   - Inspect the performance metrics: **Net Return (ROI %)**, **Win Rate**, **Profit Factor**, **Max Drawdown**, **Sharpe Ratio**, and **Total Trades**.
   - View interactive charts:
     - **Price & Signals**: A line chart of the asset price with green upward triangles representing buy execution points and red squares for sell/exit points.
     - **Equity Curve**: A filled area chart showing the growth of your portfolio value over time.
   - Check the **Trade Log**: A detailed scrollable table showing every executed trade with its entry/exit dates, prices, and net ROI/cash profit.

---

## 📊 Yahoo Finance Data Limits (Important)

Yahoo Finance restricts the historical availability of intraday price data. The UI automatically adjusts default ranges, but keep these limits in mind:
- **1 Minute (`1m`)**: Maximum 7 days of history.
- **5m, 15m, 1h**: Maximum 60 days of history.
- **1 Day (`1d`)**: Unlimited history (multi-year).

If you get a backtest error, verify your asset symbol and ensure the date range is within these parameters!
