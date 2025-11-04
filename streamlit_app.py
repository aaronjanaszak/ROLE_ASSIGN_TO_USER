import streamlit as st
import pandas as pd
from snowflake.snowpark.context import get_active_session
from snowflake.snowpark import Session
import snowflake.snowpark.functions as F

def init_session():
    """Initialize Snowflake session"""
    try:
        session = get_active_session()
        return session
    except Exception as e:
        st.error(f"Failed to get active Snowflake session: {str(e)}")
        return None

@st.cache_data(ttl=300)  # Cache for 5 minutes
def get_snowflake_users(_session):
    """Fetch all Snowflake users"""
    try:
        query = "SHOW USERS"
        result = _session.sql(query).collect()
        users = [row['name'] for row in result]
        return sorted(users)
    except Exception as e:
        st.error(f"Error fetching users: {str(e)}")
        return []

@st.cache_data(ttl=300)  # Cache for 5 minutes
def get_fr_roles(_session):
    """Fetch all Snowflake roles that start with 'FR_'"""
    try:
        query = "SHOW ROLES"
        result = _session.sql(query).collect()
        fr_roles = [row['name'] for row in result if row['name'].startswith('FR_')]
        return sorted(fr_roles)
    except Exception as e:
        st.error(f"Error fetching roles: {str(e)}")
        return []

def grant_role_to_users(session, role_name, user_list):
    """Grant a role to multiple users"""
    results = []
    errors = []
    
    for user in user_list:
        try:
            # Properly quote usernames that contain special characters like @, ., etc.
            quoted_user = f'"{user}"'
            grant_query = f"GRANT ROLE {role_name} TO USER {quoted_user}"
            session.sql(grant_query).collect()
            results.append(f"✅ Successfully granted {role_name} to {user}")
        except Exception as e:
            error_msg = f"❌ Failed to grant {role_name} to {user}: {str(e)}"
            errors.append(error_msg)
            results.append(error_msg)
    
    return results, errors

def main():
    st.set_page_config(
        page_title="Snowflake User Role Management",
        page_icon="❄️",
        layout="wide"
    )
    
    st.title("❄️ Snowflake User Role Management ❄️")
    st.markdown("Grant roles to multiple Snowflake users")
    
    # Initialize session state for selected users
    if 'selected_users' not in st.session_state:
        st.session_state.selected_users = []
    
    # Initialize session
    session = init_session()
    if not session:
        st.stop()
    
    # Create two columns for better layout
    col1, col2 = st.columns([1, 1])
    
    with col1:
        st.subheader("👥 Select Users")
        
        # Get users
        with st.spinner("Fetching Snowflake users..."):
            users = get_snowflake_users(session)
        
        if not users:
            st.warning("No users found or unable to fetch users.")
            st.stop()
        
        # Clear button (placed before multiselect to trigger rerun before widget renders)
        if st.button("🗑️ Clear Selected Users", type="secondary"):
            st.session_state.selected_users = []
            # Clear the widget state to reset the search box
            if "user_multiselect" in st.session_state:
                del st.session_state["user_multiselect"]
            st.rerun()
        
        # User selection with searchable multiselect
        selected_users = st.multiselect(
            "Search and select users:",
            options=users,
            default=st.session_state.selected_users,
            help="Type to search for users, then select multiple users from the dropdown",
            key="user_multiselect"
        )
        
        # Update session state
        st.session_state.selected_users = selected_users
        
        # Display selected users count
        if selected_users:
            st.info(f"Selected {len(selected_users)} user(s)")
    
    with col2:
        st.subheader("🔐 Select Role")
        
        # Get FR_ roles
        with st.spinner("Fetching FR_ roles..."):
            fr_roles = get_fr_roles(session)
        
        if not fr_roles:
            st.warning("No roles starting with 'FR_' found.")
            st.stop()
        
        # Role selection with searchable dropdown
        selected_role = st.selectbox(
            "Search and select a role:",
            options=[""] + fr_roles,
            help="Select a role that starts with 'FR_'"
        )
        
        if selected_role:
            st.info(f"Selected role: {selected_role}")
    
    # Display selected users in a table
    if selected_users:
        st.subheader("📋 Selected Users")
        
        # Create a DataFrame for better display
        users_df = pd.DataFrame({
            'Selected Users': selected_users,
            'Status': ['Ready to grant role'] * len(selected_users)
        })
        
        st.dataframe(
            users_df, 
            use_container_width=True,
            hide_index=True
        )
    
    # Submit button and role granting logic
    st.subheader("🚀 Grant Role")
    
    # Validation before showing submit button
    can_submit = bool(selected_users and selected_role)
    
    if not can_submit:
        if not selected_users:
            st.warning("Please select at least one user.")
        if not selected_role:
            st.warning("Please select a role.")
    
    # Submit button
    if st.button(
        "🎯 SUBMIT - Grant Role to Selected Users", 
        disabled=not can_submit,
        type="primary"
    ):
        if can_submit:
            st.subheader("📊 Grant Results")
            
            # Confirmation
            with st.expander("📋 Confirm Action", expanded=True):
                st.write(f"**Role to grant:** `{selected_role}`")
                st.write(f"**Users to receive role:** {', '.join(selected_users)}")
                st.write(f"**Total users:** {len(selected_users)}")
            
            # Execute role grants
            with st.spinner("Granting roles to users..."):
                results, errors = grant_role_to_users(session, selected_role, selected_users)
            
            # Display results
            if results:
                st.subheader("📈 Results")
                for result in results:
                    if result.startswith("✅"):
                        st.success(result)
                    else:
                        st.error(result)
                
                # Summary
                success_count = len([r for r in results if r.startswith("✅")])
                error_count = len(errors)
                
                col_success, col_error = st.columns(2)
                with col_success:
                    st.metric("Successful Grants", success_count)
                with col_error:
                    st.metric("Failed Grants", error_count)
    
    # Add some helpful information
    with st.sidebar:
        st.subheader("ℹ️ Information")
        st.markdown("""
        **How to use this app:**
        1. Select one or more users from the searchable dropdown
        2. Select a role that starts with 'FR_'
        3. Review your selections in the table
        4. Click SUBMIT to grant the role to all selected users
        
        **Note:** 
        - You need appropriate privileges to grant roles
        - The app only shows roles starting with 'FR_'
        - Results will show success/failure for each user
        - Use the "Clear Selected Users" button to reset your user selection
        """)
        
        # Session info
        if session:
            try:
                current_user = session.get_current_user()
                current_role = session.get_current_role()
                current_warehouse = session.get_current_warehouse()
                
                st.subheader("🔗 Session Info")
                st.text(f"User: {current_user}")
                st.text(f"Role: {current_role}")
                st.text(f"Warehouse: {current_warehouse}")
            except:
                st.text("Session info not available")

if __name__ == "__main__":
    main()
