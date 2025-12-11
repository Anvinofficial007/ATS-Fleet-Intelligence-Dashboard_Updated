import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import numpy as np

# ==========================================
# HELPER: TIME CONVERSION
# ==========================================
def time_str_to_hours(time_str):
    """Converts 'HH:MM:SS' string to decimal hours."""
    if pd.isna(time_str) or str(time_str).strip() in ['_', '-', 'nan']:
        return 0.0
    try:
        parts = str(time_str).split(':')
        if len(parts) == 3:
            h, m, s = map(int, parts)
            return h + m/60 + s/3600
        elif len(parts) == 2:
             h, m = map(int, parts)
             return h + m/60
    except:
        return 0.0
    return 0.0

def calc_shift_duration(row):
    """Calculates difference between Beginning and End times in hours."""
    try:
        if pd.isna(row['beginning']) or pd.isna(row['end']) or \
           str(row['beginning']).strip() in ['_', '-'] or str(row['end']).strip() in ['_', '-']:
            return 0.0
        
        b_val = time_str_to_hours(row['beginning'])
        e_val = time_str_to_hours(row['end'])
        
        # If end time is smaller than start time, assume it crossed midnight (add 24h)
        if e_val < b_val:
            return (e_val + 24) - b_val
        return e_val - b_val
    except:
        return 0.0

# ==========================================
# STEP 1: SMART DATA LOADER
# ==========================================
def load_data():
    st.sidebar.header("📂 Data Source")
    uploaded_file = st.sidebar.file_uploader("Upload Report (Fleet or Daily Log)", type=['xlsx', 'csv'])
    
    if uploaded_file is not None:
        try:
            # 1. Peek at file to find header
            try:
                # Try reading as Excel first
                df_temp = pd.read_excel(uploaded_file, header=None, nrows=20)
            except:
                # Fallback to CSV
                uploaded_file.seek(0)
                df_temp = pd.read_csv(uploaded_file, header=None, nrows=20)

            # 2. Smart Header Search
            header_row_index = -1
            file_type = "unknown"
            
            for index, row in df_temp.iterrows():
                row_str = row.astype(str).str.lower().str.replace(' ', '')
                
                # Check for OLD format
                if row_str.str.contains('platenumber').any():
                    header_row_index = index
                    file_type = "fleet_summary"
                    break
                # Check for NEW format
                elif row_str.str.contains('grouping').any() and row_str.str.contains('boom').any():
                    header_row_index = index
                    file_type = "daily_log"
                    break
            
            if header_row_index == -1:
                st.error("❌ Critical Error: Could not detect a valid header (looked for 'Plate Number' or 'Grouping').")
                return None, None

            # 3. Reload with correct header
            uploaded_file.seek(0)
            if uploaded_file.name.endswith('.csv'):
                 df = pd.read_csv(uploaded_file, header=header_row_index)
            else:
                 df = pd.read_excel(uploaded_file, header=header_row_index)

            return df, file_type

        except Exception as e:
            st.error(f"❌ Error loading file: {e}")
            return None, None
    return None, None

# ==========================================
# STEP 2: HYGIENE & CALCULATION LAYER
# ==========================================
def clean_and_process_data(df, file_type):
    # Standardize Columns
    df.columns = df.columns.astype(str).str.strip().str.lower().str.replace(' ', '_').str.replace('%', 'pct')
    
    # --------------------------------------
    # A. LOGIC FOR NEW DAILY LOG FILES
    # --------------------------------------
    if file_type == "daily_log":
        # Rename Grouping to Date if it looks like a date
        if 'grouping' in df.columns:
            df.rename(columns={'grouping': 'date'}, inplace=True)
            try:
                df['date'] = pd.to_datetime(df['date'], errors='coerce')
                # Remove rows where date is NaT (header artifacts or empty lines)
                df = df.dropna(subset=['date'])
            except:
                pass # Keep as string if parsing fails
        
        # Parse Duration Columns (convert "5:30:00" to 5.5)
        for col in ['engine_hours', 'boom_operation_time']:
            if col in df.columns:
                df[f'{col}_dec'] = df[col].apply(time_str_to_hours)
        
        # Calculate Shift Duration
        if 'beginning' in df.columns and 'end' in df.columns:
            df['shift_hours'] = df.apply(calc_shift_duration, axis=1)
            
        # 1. Non-Productive Engine Time (Idling/Transit)
        # Logic: Engine Hours - Boom Hours
        if 'engine_hours_dec' in df.columns and 'boom_operation_time_dec' in df.columns:
            df['non_productive_hours'] = df['engine_hours_dec'] - df['boom_operation_time_dec']
            # Clip negative values to 0 (just in case of bad data)
            df['non_productive_hours'] = df['non_productive_hours'].clip(lower=0)
            
        # 2. Site Utilization (Shift Adherence)
        # Logic: Engine Hours / Shift Duration
        if 'shift_hours' in df.columns and 'engine_hours_dec' in df.columns:
            df['site_utilization_pct'] = (df['engine_hours_dec'] / df['shift_hours']) * 100
            df['site_utilization_pct'] = df['site_utilization_pct'].fillna(0).replace([np.inf, -np.inf], 0)

        # 3. Work Efficiency (True Productivity)
        # Logic: Boom Hours / Engine Hours
        if 'boom_operation_time_dec' in df.columns and 'engine_hours_dec' in df.columns:
            df['work_efficiency_pct'] = (df['boom_operation_time_dec'] / df['engine_hours_dec']) * 100
            df['work_efficiency_pct'] = df['work_efficiency_pct'].fillna(0).replace([np.inf, -np.inf], 0)

    # --------------------------------------
    # B. LOGIC FOR OLD FLEET SUMMARY FILES
    # --------------------------------------
    # Standardize Columns
    df.columns = df.columns.astype(str).str.strip().str.lower().str.replace(' ', '_')
    
    # Map varying column names to standard internal names
    col_map = {
        'start_odometer': 'start_km',
        'end_odometer': 'end_km',
        'total_distance': 'total_km',
        'trip_count': 'trips',
        'idling_hours': 'idling',
        'total_engine_hours': 'engine_hours'
    }
    df.rename(columns=col_map, inplace=True)

    # --------------------------------------
    # NEW: LOGIC FOR INSIGHTS (Idling & Utilization)
    # --------------------------------------
    # Ensure numeric types for new columns
    for col in ['trips', 'idling', 'engine_hours', 'total_km']:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
            
    # Calculate Utilization Efficiency %
    # Formula: (Engine Hours - Idling Hours) / Engine Hours
    if 'engine_hours' in df.columns and 'idling' in df.columns:
        df['moving_hours'] = df['engine_hours'] - df['idling']
        df['utilization_efficiency'] = (df['moving_hours'] / df['engine_hours']) * 100
        df['utilization_efficiency'] = df['utilization_efficiency'].fillna(0) # Handle divide by zero
    else:
        df['utilization_efficiency'] = 0

    # --------------------------------------
    # EXISTING LOGIC (Preserved)
    # --------------------------------------
    if 'plate_number' in df.columns:
        df['plate_number'] = df['plate_number'].astype(str).str.replace(r'\.0$', '', regex=True)
        df = df.dropna(subset=['plate_number'])
        # Double check: Remove rows where 'location' says "Total Mileage Covered"
        if 'location' in df.columns:
            df = df[~df['location'].astype(str).str.contains("Total Mileage", case=False, na=False)]

    # Status extraction
    # Feature Extraction: Status
    if 'plate_number' in df.columns:
        def extract_status(val):
            val = str(val).upper()
            if 'BACKUP' in val:
                return "⚠️ Depot Backup"
            elif 'TRANSFER' in val:
                return "🔄 Transfer"
            elif 'RT-' in val or 'ROUTE' in val:
                return "🚚 On Route"
            elif 'SALES' in val:
                return "💰 For Sales/Decision"
            else:
                return "✅ Active Standard"
        df['operational_status'] = df['plate_number'].apply(extract_status)
    else:
        df['operational_status'] = "Unknown"
    
    # --------------------------------------
    # FEATURE: AUDIT & AUTO-CORRECTION
    # --------------------------------------
    df['audit_status'] = "Pass"
    df['audit_notes'] = ""
    
    if 'total_km' in df.columns and 'start_km' in df.columns and 'end_km' in df.columns:
        df['calculated_total'] = df['end_km'] - df['start_km']
        tolerance = 1.0 
        
        # 1. Identify Sensor Errors (Negative Distance)
        sensor_error_mask = (df['end_km'] < df['start_km'])
        df.loc[sensor_error_mask, 'audit_status'] = "Sensor Error"
        df.loc[sensor_error_mask, 'audit_notes'] = "End Km < Start Km. Check Odometer."
        
        # 2. Identify Manual Entry Errors (Math Mismatch)
        math_error_mask = (
            (~sensor_error_mask) & 
            (abs(df['total_km'] - df['calculated_total']) > tolerance)
        )
        
        if math_error_mask.any():
            df.loc[math_error_mask, 'audit_status'] = "Manual Entry Error"
            df.loc[math_error_mask, 'audit_notes'] = "Total corrected based on Odometer."
            # FIX: Auto-correct only reasonable errors, not massive corruptions
            df.loc[math_error_mask, 'total_km'] = df.loc[math_error_mask, 'calculated_total']

    return df



# ==========================================
# STEP 3: INTERACTIVITY (FILTERS)
# ==========================================
def apply_filters(df, file_type):
    st.sidebar.markdown("---")
    st.sidebar.header("🔍 Filter Options")
    
    filtered_df = df.copy()
    
    # Filter for Dates (Specific to Daily Log)
    if file_type == "daily_log" and 'date' in df.columns:
        min_date = df['date'].min()
        max_date = df['date'].max()
        if pd.notnull(min_date) and pd.notnull(max_date):
            date_range = st.sidebar.date_input(
                "📅 Select Date Range",
                [min_date, max_date],
                min_value=min_date,
                max_value=max_date
            )
            if len(date_range) == 2:
                filtered_df = filtered_df[
                    (filtered_df['date'].dt.date >= date_range[0]) & 
                    (filtered_df['date'].dt.date <= date_range[1])
                ]
        # Filter 1: Audit Status
    audit_opts = ['All', 'Pass', 'Manual Entry Error', 'Sensor Error']
    selected_audit = st.sidebar.selectbox("🛡️ Audit Filter", audit_opts)
    if selected_audit != 'All':
        filtered_df = filtered_df[filtered_df['audit_status'] == selected_audit]

    # Filter 2: Operational Status
    if 'operational_status' in df.columns:
        statuses = ['All'] + sorted(df['operational_status'].unique().tolist())
        selected_status = st.sidebar.selectbox("🚦 Select Status", statuses)
        if selected_status != 'All':
            filtered_df = filtered_df[filtered_df['operational_status'] == selected_status]

    # Filter 3: Make (RESTORED)
    if 'make' in df.columns:
        makes = ['All'] + sorted(df['make'].dropna().astype(str).unique().tolist())
        selected_make = st.sidebar.selectbox("🚗 Select Make", makes)
        if selected_make != 'All':
            filtered_df = filtered_df[filtered_df['make'].astype(str) == selected_make]
    # Filter for Location/Status (Generic)
    if 'location' in df.columns:
        locations = ['All'] + sorted(df['location'].astype(str).unique().tolist())
        selected_loc = st.sidebar.selectbox("📍 Select Location", locations)
        if selected_loc != 'All':
            filtered_df = filtered_df[filtered_df['location'] == selected_loc]
            
    return filtered_df

# ==========================================
# STEP 4: INTELLIGENCE & REPORTING
# ==========================================
def visualize_fleet_intelligence(df, file_type):
    
    
    # --------------------------------------
    # A. VISUALIZATION FOR DAILY LOG (NEW)
    # --------------------------------------
    if file_type == "daily_log":
        st.markdown("---")
        st.subheader("🏗️ Heavy Machinery & Shift Analysis")
        
        # 1. KPI Cards
        total_shift = df['shift_hours'].sum()
        total_engine = df['engine_hours_dec'].sum()
        total_boom = df['boom_operation_time_dec'].sum()
        avg_site_util = df['site_utilization_pct'].mean()
        avg_work_eff = df['work_efficiency_pct'].mean()

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("⏱️ Total Shift Hours", f"{total_shift:,.0f} h")
        c2.metric("🚜 Engine Runtime", f"{total_engine:,.0f} h", help="Total hours engine was ON")
        c3.metric("🏗️ Boom (Work) Time", f"{total_boom:,.0f} h", help="Total hours hydraulic boom was active")
        c4.metric("⚙️ True Work Efficiency", f"{avg_work_eff:.1f}%", help="% of Engine Time spent doing Boom Work")
        
        st.markdown("---")
        
        # 2. Charts
        tab1, tab2, tab3 = st.tabs(["📊 Productivity (Work vs Idle)", "📉 Efficiency Trend", "🕒 Shift Adherence"])
        
        with tab1:
            st.caption("Daily breakdown: How much of the engine runtime was 'Productive Boom Work' vs 'Idle/Transit'?")
            # Stacked Bar Chart
            fig_stack = px.bar(
                df, x='date', 
                y=['boom_operation_time_dec', 'non_productive_hours'],
                title="Daily Engine Usage: Work vs. Non-Productive",
                labels={'value': 'Hours', 'date': 'Date', 'variable': 'Activity Type'},
                color_discrete_map={'boom_operation_time_dec': '#00CC96', 'non_productive_hours': '#EF553B'}
            )
            # Rename legend
            new_names = {'boom_operation_time_dec': 'Boom Work (Productive)', 'non_productive_hours': 'Idle / Transit (Non-Productive)'}
            fig_stack.for_each_trace(lambda t: t.update(name = new_names[t.name]))
            st.plotly_chart(fig_stack, use_container_width=True)
            
        with tab2:
            st.caption("Is the machine being used more efficiently over time?")
            # Dual Line Chart
            fig_line = go.Figure()
            fig_line.add_trace(go.Scatter(x=df['date'], y=df['work_efficiency_pct'], name='Work Efficiency % (Boom/Engine)', line=dict(color='#636EFA', width=3)))
            fig_line.add_trace(go.Scatter(x=df['date'], y=df['site_utilization_pct'], name='Site Utilization % (Engine/Shift)', line=dict(color='#FFA15A', width=3, dash='dot')))
            fig_line.update_layout(title="Efficiency Trends", yaxis_title="Percentage (%)", hovermode="x unified")
            st.plotly_chart(fig_line, use_container_width=True)
            
        with tab3:
            st.caption("Comparison: Total Shift Length vs. Actual Engine Usage")
            fig_group = px.bar(
                df, x='date', 
                y=['shift_hours', 'engine_hours_dec'],
                barmode='group',
                title="Availability vs. Usage",
                labels={'value': 'Hours', 'variable': 'Metric'},
                color_discrete_sequence=['#AB63FA', '#19D3F3']
            )
            new_names_2 = {'shift_hours': 'Total Shift Duration', 'engine_hours_dec': 'Actual Usage (Engine On)'}
            fig_group.for_each_trace(lambda t: t.update(name = new_names_2[t.name]))
            st.plotly_chart(fig_group, use_container_width=True)

    # --------------------------------------
    # B. VISUALIZATION FOR FLEET SUMMARY (OLD)
    # --------------------------------------

    elif file_type == "fleet_summary":
        st.markdown("---")
        total_km = df['total_km'].sum() if 'total_km' in df.columns else 0
        active_vehicles = df['plate_number'].nunique() if 'plate_number' in df.columns else 0
        total_idling = df['idling'].sum() if 'idling' in df.columns else 0
        avg_efficiency = df['utilization_efficiency'].mean() if 'utilization_efficiency' in df.columns else 0
        
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("🌍 Total Distance", f"{total_km:,.0f} km")
        col2.metric("🚛 Vehicles", active_vehicles)
        col3.metric("⏳ Idling Time", f"{total_idling:,.1f} hrs", delta_color="inverse", help="Total hours engine was on but not moving")
        col4.metric("⚙️ Fleet Efficiency", f"{avg_efficiency:.1f}%", help="% of Engine ON time spent actually moving")
    
        st.markdown("---")
    
        # 2. NEW INSIGHTS: EFFICIENCY & BEHAVIOR
        if 'idling' in df.columns and 'total_km' in df.columns:
            st.subheader("📉 Efficiency & Behavior Analysis")
            tab_scatter, tab_hist = st.tabs(["Idling vs Distance", "Efficiency Distribution"])
            
            with tab_scatter:
                st.caption("Are vehicles with high mileage also idling excessively?")
                fig_scatter = px.scatter(
                    df, x='total_km', y='idling', 
                    color='operational_status' if 'operational_status' in df.columns else None,
                    size='trips' if 'trips' in df.columns else None,
                    hover_data=['plate_number'],
                    title="Distance vs. Idling (Bubble Size = Trip Count)"
                )
                st.plotly_chart(fig_scatter, use_container_width=True)
                
            with tab_hist:
                if 'utilization_efficiency' in df.columns:
                    fig_hist = px.histogram(
                        df, x='utilization_efficiency', nbins=20, 
                        title="Fleet Efficiency Histogram",
                        labels={'utilization_efficiency': 'Efficiency % (Moving / Total Engine Time)'},
                        color_discrete_sequence=['#00CC96']
                    )
                    st.plotly_chart(fig_hist, use_container_width=True)

        
    
    
        # 3. EXISTING CHARTS (Consolidated)
        st.subheader("🏭 Composition & Location")
        c1, c2 = st.columns(2)
        with c1:
            if 'make' in df.columns:
                st.plotly_chart(px.pie(df, names='make', hole=0.4, title="Fleet by Make"), use_container_width=True)
        with c2:
            if 'location' in df.columns:
                st.plotly_chart(px.bar(df['location'].value_counts().reset_index(), x='count', y='location', orientation='h', title="Assets by Location"), use_container_width=True)
        # 3. Charts Row 2: Operational Intelligence
        st.subheader("🚦 Operational Status Intelligence")
        col_status, col_matrix = st.columns(2)
        with col_status:
            st.caption("Breakdown of Fleet Roles")
            if 'operational_status' in df.columns:
                status_counts = df['operational_status'].value_counts().reset_index()
                status_counts.columns = ['Status', 'Count']
                fig_status = px.bar(status_counts, x='Count', y='Status', text='Count',
                                    color='Status', color_discrete_sequence=px.colors.qualitative.Safe)
                st.plotly_chart(fig_status, use_container_width=True)
        with col_matrix:
            st.caption("Role Distribution per Branch")
            if 'location' in df.columns:
                fig_matrix = px.histogram(df, x="location", color="operational_status", 
                                          barmode='group')
                st.plotly_chart(fig_matrix, use_container_width=True)
    
        # 4. Charts Row 3: Advanced Asset Utilization
        st.markdown("---")
        st.subheader("🚀 Are we overworking or underusing our assets?")
        
        tab1, tab2, tab3 = st.tabs(["📊 Distribution (Histogram)", "🏆 Top/Bottom Performers", "📦 Status Analysis (Box Plot)"])
        
        # Tab 1: Histogram
        with tab1:
            st.caption("Identify 'Idle' vs 'Overworked' groups.")
            if 'total_km' in df.columns:
                fig_hist = px.histogram(df, x="total_km", nbins=20, title="Distance Distribution",
                                        color_discrete_sequence=['#3366CC'])
                fig_hist.update_layout(bargap=0.1)
                st.plotly_chart(fig_hist, use_container_width=True)
                
        # Tab 2: Top/Bottom lists
        with tab2:
            col_top, col_bot = st.columns(2)
            if 'plate_number' in df.columns and 'total_km' in df.columns:
                sorted_df = df.sort_values(by='total_km', ascending=False)
                with col_top:
                    st.write("🔥 **Top 5 Highest Utilization**")
                    cols = ['plate_number', 'make', 'total_km', 'operational_status']
                    st.dataframe(sorted_df[cols].head(5), hide_index=True)
                with col_bot:
                    st.write("🧊 **Top 5 Lowest Utilization**")
                    st.dataframe(sorted_df[cols].tail(5), hide_index=True)
                    
        # Tab 3: Status Box Plot
        with tab3:
            st.caption("Does 'Backup' status actually mean low mileage?")
            if 'operational_status' in df.columns and 'total_km' in df.columns:
                fig_box_stat = px.box(df, x='operational_status', y='total_km', color='operational_status',
                                      points="all", title="Utilization by Operational Role")
                st.plotly_chart(fig_box_stat, use_container_width=True)

    # 4. RAW DATA
    with st.expander("📋 Detailed Fleet Data"):
        st.dataframe(df, use_container_width=True)


# ==========================================
# MAIN APP FLOW
# ==========================================
def main():
    st.set_page_config(page_title="ATS Fleet Tool", layout="wide")
    st.title("🚛 ATS Fleet Audit & Intelligence Tool")
    
    raw_data, file_type = load_data()
    
    if raw_data is not None:
        st.success(f"✅ File Loaded Successfully! Detected Type: **{file_type.replace('_', ' ').title()}**")
        processed_data = clean_and_process_data(raw_data, file_type)
        if processed_data is not None:
            filtered_data = apply_filters(processed_data, file_type)
            visualize_fleet_intelligence(filtered_data, file_type)
            st.markdown("---")
            st.subheader("📥 Export Audited Data")
            csv_buffer = filtered_data.to_csv(index=False).encode('utf-8')
            st.download_button("Download Audit Report (CSV)", csv_buffer, "fleet_audit_report.csv", "text/csv")
if __name__ == "__main__":
    main()
