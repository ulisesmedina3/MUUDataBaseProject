import streamlit as st

st.header("Sign Up")
st.page_link("pages/home_page.py", label="Already have an account? Log in")

with st.form("signup_form"):
    st.text_input("Username")
    st.text_input("Password", type="password")
    submitted = st.form_submit_button("Sign Up", use_container_width=True)