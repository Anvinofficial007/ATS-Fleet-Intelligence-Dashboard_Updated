
# 🚛 ATS Fleet Audit & Intelligence Tool
![Python](https://img.shields.io/badge/Python-3.9%2B-blue)
![Streamlit](https://img.shields.io/badge/Built%20With-Streamlit-red)
![Plotly](https://img.shields.io/badge/Visualization-Plotly-green)
![Status](https://img.shields.io/badge/Status-Internship%20Submission-orange)

A comprehensive **Streamlit** dashboard designed to analyze fleet performance, audit log data for errors, and visualize heavy machinery utilization. This tool processes two distinct data formats (Daily Logs and Fleet Summaries) to provide actionable insights into operational efficiency.

## 📖 Overview

Managing fleet data often involves dealing with inconsistent file formats, manual entry errors, and raw timestamps. This application solves these challenges by:

1.  **Auto-detecting** file formats (Excel/CSV) and identifying variable header locations.
2.  **Cleaning** data by standardizing column names and converting time formats (HH:MM:SS) to decimal hours.
3.  **Auditing** records to automatically flag sensor errors (e.g., negative distance) or manual math mismatches.
4.  **Visualizing** critical KPIs like Site Utilization, Work Efficiency, and Idling trends.

## ✨ Key Features

### 1\. Smart Data Ingestion

  * **Format Agnostic:** Automatically distinguishes between "Daily Log" (Heavy Machinery) and "Fleet Summary" (Vehicles) files based on content keywords.
  * **Header Search:** Intelligently scans the first 20 rows to find the correct header, bypassing metadata or empty lines at the top of files.

### 2\. Operational Intelligence (Dual Mode)

The app adapts its logic based on the detected file type:

**🏗️ Mode A: Heavy Machinery (Daily Logs)**

  * **Shift Adherence:** Compares Total Shift Hours vs. Actual Engine Runtime.
  * **True Productivity:** Calculates **Work Efficiency %** (Boom Operation Time / Engine Hours).
  * **Non-Productive Time:** Isolates idling or transit time.

**🚛 Mode B: Fleet Vehicles (Summary)**

  * **Status Extraction:** Regex-based categorization of vehicles (e.g., "Depot Backup", "On Route", "Transfer").
  * **Fleet Efficiency:** Analyzes Idling Hours vs. Total Engine Hours.
  * **Utilization Matrix:** Heatmaps of vehicle roles per location.

### 3\. Automated Auditing 🛡️

  * **Sensor Validation:** Flags instances where End Odometer \< Start Odometer.
  * **Math Checks:** Verifies `Total KM` against (`End` - `Start`).
  * **Auto-Correction:** Capable of auto-correcting minor manual entry errors within a specific tolerance.

## 🛠️ Tech Stack

  * **Language:** Python
  * **Frontend:** Streamlit
  * **Data Manipulation:** Pandas, NumPy
  * **Visualization:** Plotly Express, Plotly Graph Objects

## 🚀 Installation & Usage

### Prerequisites

Ensure you have Python installed. Clone the repository and install the dependencies.

```bash
git clone https://github.com/yourusername/fleet-audit-tool.git
cd fleet-audit-tool
pip install streamlit pandas plotly openpyxl
```

### Running the App

Run the application using the Streamlit CLI:

```bash
streamlit run app10.py
```

### How to Use

1.  **Upload:** Drag and drop your `.xlsx` or `.csv` file into the sidebar.
2.  **Filter:** Use the sidebar to filter by Date, Audit Status (Pass/Fail), Make, or Location.
3.  **Analyze:**
      * View **KPI Cards** for high-level metrics.
      * Switch between tabs for **Productivity**, **Efficiency Trends**, and **Shift Adherence**.
      * Expand the **Detailed Fleet Data** section to see the raw audited table.
4.  **Export:** Click the "Download Audit Report" button to get the cleaned and audited CSV.

## 📊 Logic & Calculations

The application performs several domain-specific calculations:

  * **Time Conversion:** Converts `5:30:00` strings into `5.5` float hours.
  * **Midnight Crossing:** Automatically detects if a shift ends the next day (e.g., Start 22:00, End 02:00) and adjusts duration calculation.
  * **Site Utilization:** $\frac{\text{Engine Hours}}{\text{Total Shift Duration}} \times 100$
  * **Work Efficiency (Cranes):** $\frac{\text{Boom Operation Time}}{\text{Engine Hours}} \times 100$

## 📂 Project Structure

```
├── app10.py             # Main application source code
├── requirements.txt     # Python dependencies
├── data/                # (Optional) Sample data files
└── README.md            # Project documentation
```

## 🤝 Contributing

Contributions, issues, and feature requests are welcome\!

1.  Fork the Project
2.  Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3.  Commit your Changes (`git commit -m 'Add some AmazingFeature'`)
4.  Push to the Branch (`git push origin feature/AmazingFeature`)
5.  Open a Pull Request

## 📄 License

Distributed under the MIT License. See `LICENSE` for more information.




LINK: ats-fleet-intelligence-dashboardupdated-9xe7nbfwtwzzxecvuitx2n.streamlit.app
