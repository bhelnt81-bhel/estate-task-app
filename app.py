import streamlit as st
import pandas as pd
import os
import requests
from datetime import date, timedelta

# Page configurations optimized for mobile layouts
st.set_page_config(page_title="Estate Office Task Engine", page_icon="🏢", layout="centered")

st.title("🏢 Estate Office Task Manager")
st.caption("Internal Progressive Web App for Team Coordination")

# Local Database File
CSV_FILE = "tasks.csv"

# Fetch latest data
if os.path.exists(CSV_FILE):
    df = pd.read_csv(CSV_FILE)
else:
    df = pd.DataFrame(columns=["ID", "Occasion", "Job Name", "Activity", "Assigned Officer", "Deadline", "Status"])

def save_data(data_df):
    data_df.to_csv(CSV_FILE, index=False)
    
    # Background sync to Google Sheets via Webhook
    try:
        webhook_url = st.secrets.get("gsheets_webhook_url", None)
        if webhook_url:
            payload = data_df.to_dict(orient="records")
            # Fire and forget with short timeout to prevent UI lag
            requests.post(webhook_url, json=payload, timeout=3)
    except Exception as e:
        # Fails silently so app doesn't crash if offline
        print(f"Webhook sync failed: {e}")

def render_dashboard(data_df):
    st.subheader("Current Township Operations Status")
    if not data_df.empty and data_df["ID"].notna().any():
        total_tasks = len(data_df)
        pending_count = len(data_df[data_df["Status"] == "Pending"])
        in_progress_count = len(data_df[data_df["Status"] == "In Progress"])
        completed_count = len(data_df[data_df["Status"] == "Completed"])
        
        # 1. Visual Progress Bar
        progress = completed_count / total_tasks if total_tasks > 0 else 0
        st.progress(progress, text=f"Overall Completion: {int(progress * 100)}%")
        
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Activities", total_tasks)
        col2.metric("Pending/In Progress", pending_count + in_progress_count, delta_color="inverse")
        col3.metric("Completed Tasks", completed_count)
        
        st.markdown("---")
        st.subheader("Officer Workload")
        # Create a stacked bar chart of tasks by officer and status
        chart_data = data_df.groupby(["Assigned Officer", "Status"]).size().unstack(fill_value=0)
        st.bar_chart(chart_data)
        
        st.markdown("---")
        st.subheader("Task Directory")
        
        # 2. Filtering & Search
        f_col1, f_col2, f_col3 = st.columns(3)
        with f_col1:
            filter_occ = st.selectbox("Filter by Event", ["All"] + list(data_df["Occasion"].dropna().unique()))
        with f_col2:
            filter_status = st.selectbox("Filter by Status", ["All", "Pending", "In Progress", "Completed"])
        with f_col3:
            filter_officer = st.selectbox("Filter by Officer", ["All"] + list(data_df["Assigned Officer"].dropna().unique()))
            
        search_term = st.text_input("🔍 Search Activities or Job Names")
        
        filtered_df = data_df.copy()
        if filter_occ != "All":
            filtered_df = filtered_df[filtered_df["Occasion"] == filter_occ]
        if filter_status != "All":
            filtered_df = filtered_df[filtered_df["Status"] == filter_status]
        if filter_officer != "All":
            filtered_df = filtered_df[filtered_df["Assigned Officer"] == filter_officer]
        if search_term:
            filtered_df = filtered_df[
                filtered_df["Activity"].str.contains(search_term, case=False, na=False) | 
                filtered_df["Job Name"].str.contains(search_term, case=False, na=False)
            ]
            
        # Color-coded dataframe display
        def color_status(val):
            if val == "Completed": return 'color: #28a745'
            elif val == "In Progress": return 'color: #ffc107'
            elif val == "Pending": return 'color: #dc3545'
            return ''
            
        try:
            styled_df = filtered_df.style.map(color_status, subset=['Status'])
        except AttributeError:
            styled_df = filtered_df.style.applymap(color_status, subset=['Status'])
            
        st.dataframe(styled_df, use_container_width=True, hide_index=True)
    else:
        st.info("The live database is empty. Add tasks manually first.")

# Core Setup Data
officers_list = ["Amit Tyagi", "Omender Singh", "Dhan Singh", "Srikanta Sahoo", "Himanshu Kumar", "Santosh Kumar", "Ajay Verma", "Naveen Kumar", "Jasbeer Singh"]
occasions_list = ["Yoga Day", "15th August", "26th January", "Holi", "General Infrastructure", "Other (Custom)"]

# 2. Sidebar Navigation / User Authentication
st.sidebar.header("🔐 User Access Portal")
current_user = st.sidebar.selectbox("Select Your Name:", officers_list)

# ---------------------------------------------------------
# INTERFACE A: THE BOSS ENGINE
# ---------------------------------------------------------
if current_user == "Amit Tyagi":
    st.header("👑 Administrator Control Panel")
    
    tab_view, tab_single, tab_bulk = st.tabs(["📊 Live Overview Dashboard", "➕ Assign Single Task", "🚀 Bulk Template Deployer"])
    
    with tab_view:
        render_dashboard(df)
            
    with tab_single:
        st.subheader("Delegate an Isolated Task")
        with st.form("single_task_form", clear_on_submit=True):
            occ = st.selectbox("Occasion/Event Type", occasions_list)
            custom_occ = st.text_input("If 'Other (Custom)', please specify:")
            job = st.text_input("Job Cluster Name (e.g., Civil Work, Electrical)")
            act = st.text_area("Detailed Action Plan/Activity")
            assignee = st.selectbox("Assign Responsibility to:", officers_list[1:]) # Excludes Amit Tyagi
            t_date = st.date_input("Target Completion Date", value=date.today() + timedelta(days=2))
            
            if st.form_submit_button("Inject Task into Tracker"):
                final_occ = custom_occ if occ == "Other (Custom)" and custom_occ.strip() else occ
                next_id = int(df["ID"].max() + 1) if not df.empty and pd.api.types.is_numeric_dtype(df["ID"]) else 1
                new_row = pd.DataFrame([{
                    "ID": next_id, "Occasion": final_occ, "Job Name": job,
                    "Activity": act, "Assigned Officer": assignee,
                    "Deadline": str(t_date), "Status": "Pending"
                }])
                combined_df = pd.concat([df, new_row], ignore_index=True)
                save_data(combined_df)
                st.success(f"Successfully designated task to {assignee}!")
                st.rerun()

    with tab_bulk:
        st.subheader("Duplicate Past Event Tasks")
        st.write("Automatically copy all tasks from a previous occurrence of an event, assign them round-robin, and set a new deadline.")
        
        existing_occasions = df["Occasion"].dropna().unique().tolist() if not df.empty else []
        
        if not existing_occasions:
            st.info("No past events found in the database. Add tasks manually first.")
        else:
            default_index = existing_occasions.index("Yoga Day") if "Yoga Day" in existing_occasions else 0
            selected_occasion = st.selectbox("Select Past Event to Duplicate:", existing_occasions, index=default_index)
            target_deadline = st.date_input("Set Global Target Completion Date for New Tasks:", value=date.today() + timedelta(days=5))
            
            if st.button(f"⚡ Duplicate Latest Tasks for {selected_occasion}"):
                past_tasks = df[df["Occasion"] == selected_occasion]
                
                if not past_tasks.empty:
                    latest_deadline = past_tasks["Deadline"].max()
                    latest_tasks = past_tasks[past_tasks["Deadline"] == latest_deadline]
                    
                    template_tasks = latest_tasks.drop_duplicates(subset=["Job Name", "Activity"]).to_dict('records')
                    
                    start_id = int(df["ID"].max() + 1) if not df.empty and pd.api.types.is_numeric_dtype(df["ID"]) else 1
                    new_rows_list = []
                    
                    available_officers = officers_list[1:]
                    
                    for i, task in enumerate(template_tasks):
                        assigned_to = available_officers[i % len(available_officers)]
                        new_rows_list.append({
                            "ID": start_id + i,
                            "Occasion": selected_occasion,
                            "Job Name": task["Job Name"],
                            "Activity": task["Activity"],
                            "Assigned Officer": assigned_to,
                            "Deadline": str(target_deadline),
                            "Status": "Pending"
                        })
                        
                    generated_df = pd.DataFrame(new_rows_list)
                    updated_master_df = pd.concat([df, generated_df], ignore_index=True)
                    
                    with st.spinner("Writing structural records to local database..."):
                        save_data(updated_master_df)
                    st.success(f"Success! Duplicated {len(template_tasks)} tasks for {selected_occasion}.")
                    st.rerun()

# ---------------------------------------------------------
# INTERFACE B: THE FIELD OFFICERS DASHBOARD
# ---------------------------------------------------------
else:
    st.header(f"📋 Field Operations Matrix: {current_user}")
    
    tab_my_tasks, tab_view = st.tabs(["📋 My Pending Tasks", "📊 Live Overview Dashboard"])
    
    with tab_my_tasks:
        # Filter the spreadsheet down strictly to the specific officer
        my_active_tasks = df[df["Assigned Officer"] == current_user]
        
        if my_active_tasks.empty:
            st.success("🎉 Excellent. You have zero outstanding allocations right now.")
            st.balloons()
        else:
            all_done = (my_active_tasks["Status"] == "Completed").all()
            if all_done:
                st.success("🌟 All your assigned tasks are completed! Great job!")
                st.balloons()
            else:
                pending_num = len(my_active_tasks[my_active_tasks['Status'] != 'Completed'])
                st.info(f"You have {pending_num} activities awaiting resolution.")
            
            # Loop through each assigned task and build a clear list
            for idx, row in my_active_tasks.iterrows():
                st.markdown("---")
                
                # Visual Badges
                status_color = "🔴" if row['Status'] == "Pending" else "🟡" if row['Status'] == "In Progress" else "🟢"
                
                st.markdown(f"### {status_color} {row['Activity']}")
                st.caption(f"**Event:** {row['Occasion']} &nbsp;|&nbsp; **Category:** {row['Job Name']} &nbsp;|&nbsp; **Deadline:** {row['Deadline']}")
                
                # Interactive field selector for changing state (auto-saves on change)
                status_options = ["Pending", "In Progress", "Completed"]
                current_status_idx = status_options.index(row['Status']) if row['Status'] in status_options else 0
                
                updated_status = st.radio(
                    "Progress Update:",
                    options=status_options,
                    index=current_status_idx,
                    key=f"status_select_{row['ID']}",
                    horizontal=True
                )
                
                if updated_status != row['Status']:
                    df.loc[idx, 'Status'] = updated_status
                    save_data(df)
                    if hasattr(st, "toast"):
                        st.toast("Task auto-saved!")
                    st.rerun()

    with tab_view:
        render_dashboard(df)
