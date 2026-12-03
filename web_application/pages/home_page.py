import streamlit as st

st.set_page_config(page_title="MUU Data Portal", page_icon="MUU", layout="centered")

st.title("Welcome to the MUU Data Portal")
st.write("Sign in to access the vehicle tracking data portal")
st.page_link("pages/sign_up.py", label="Don't have an account? Sign up")

with st.form("login_form"):
    username = st.text_input("Username")
    st.text_input("Password", type="password")
    submitted = st.form_submit_button("Log in", use_container_width=True)

if submitted:
    username = username.strip()
    if username:
        st.session_state["username"] = username
        st.session_state["logged_in"] = True
        st.switch_page("pages/landing_page.py")
    else:
        st.error("Enter a username to log in.")