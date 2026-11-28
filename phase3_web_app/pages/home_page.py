import streamlit as st

st.set_page_config(page_title="MUU Data Portal", page_icon="MUU", layout="centered")

st.title("Welcome to the MUU Data Portal")
st.write("Sign in to access the vehicle tracking data portal.")

with st.form("login_form"):
    st.text_input("Username")
    st.text_input("Password", type="password")
    submitted = st.form_submit_button("Log in", use_container_width=True)

if submitted:
    st.info("Login is a placeholder and is not connected to authentication yet.")