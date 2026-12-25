"""
SwachhLoop SI — Terms and Privacy
===================================
Shown from the landing and sign-in pages. Keep it true: change it whenever the
app starts to store, show or share something else.
"""

import streamlit as st

TERMS = """
#### Using SwachhLoop SI

- **What it is.** SwachhLoop SI is a student project for reporting waste in Keralam. It is not a government website.
- **Report honestly.** Send only real reports and photos you took yourself. Don't accuse a person by name, and keep faces and vehicle numbers out of your photos.
- **Stay safe.** Don't touch the waste or enter private land to take a photo.
- **Deadlines are targets.** The times shown are goals, not a legal promise that a place will be cleaned.
- **Other authorities.** The helpline numbers belong to other organisations. SwachhLoop does not contact them or file legal complaints for you.
- **Your account.** Keep your password to yourself. Accounts used for false or abusive reports can be switched off.

#### Your information

- **What is kept.** Your name, email, phone and ward if you give them, your reports with their places and photos, and a record of actions in the app. Your password is stored only in a scrambled form.
- **Camera and location.** They are used only when you press their button, for one photo or one position. You are not followed.
- **Who sees it.** Municipal staff and administrators see your reports and your name. The assigned cleaner sees the report and its photo. Other signed-in users can see the title and place of a report on the map, but not your name.
- **Where it is kept.** On servers run by Supabase and Render, which are outside India.
"""


@st.dialog("Terms and privacy", width="large")
def show_terms() -> None:
    st.markdown(TERMS)
