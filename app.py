from openai import OpenAI
import streamlit as st
from streamlit_js_eval import streamlit_js_eval

st.set_page_config(page_title="Streamlit Chat", page_icon="💬")
st.title("Chatbot")

if "setup_complete" not in st.session_state:
    st.session_state.setup_complete = False
if "user_message_count" not in st.session_state:
    st.session_state.user_message_count = 0
if "feedback_shown" not in st.session_state:
    st.session_state.feedback_shown = False
if "messages" not in st.session_state:
    st.session_state.messages = []
if "chat_complete" not in st.session_state: #to track completion of interview
    st.session_state.chat_complete = False

def complete_setup():
    st.session_state.setup_complete = True

def show_feedback():
    st.session_state.feedback_shown = True

#show setup form only if setup is incomplete
if not st.session_state.setup_complete:

    st.subheader('Personal information', divider='rainbow')

    if "name" not in st.session_state:
        st.session_state["name"] = ""
    if "experience" not in st.session_state:
        st.session_state["experience"] = ""
    if "skills" not in st.session_state:
        st.session_state["skills"] = ""

    name = st.text_input(label = "Name", max_chars= 40, placeholder="Enter your name")

    #Use text area instead of text_input for larger space

    experience = st.text_area(label = "Experience", value="", height=None, max_chars=200, placeholder="Describe your experience")

    skills = st.text_area(label = "Skills", value="", height=None, max_chars=200, placeholder="List your skills")

    st.subheader('Company and Position', divider = 'rainbow')

    if "level" not in st.session_state:
        st.session_state["level"] = "Junior"
    if "position" not in st.session_state:
        st.session_state["position"] = "Data Scientist"
    if "company" not in st.session_state:
        st.session_state["company"] = "Amazon"

    #organize layout into 2 columns to enhance UI
    col1, col2 = st.columns(2)
    #add radio buttons for the position level
    with col1: #with statement to access it and define its radio logic button within it
        st.session_state["level"] = st.radio(
            "Choose level",
            key="visibility",
            options=["Junior", "Mid-level", "Senior"],
        )
    #dropdown menu for position selector
    with col2:
        st.session_state["position"] = st.selectbox(
    "Choose a position",
    ("Data Scientist", "Data Engineer", "ML Engineer", "BI Analyst", "Financial Analyst"))

    st.session_state["company"] = st.selectbox(
        "Choose a Company",
        ("Amazon", "Meta", "Udemy", "365 Company", "Nestle", "LinkedIn", "Spotify"))

    st.write(f"**Your information**: {st.session_state['level']} {st.session_state['position']} at {st.session_state['company']}")

    #add button to complete setup phase and turn setup_complete session state to true causing form to disappear
    #ensures user completes setup phase before moving on to interview phase
    if st.button("Start Interview", on_click=complete_setup):
        st.write("Setup complete. Starting interview...")

# Check for 3 things before showing interview chat: setup phase complete, feedback not shown yet, and  interview not complete
if st.session_state.setup_complete and not st.session_state.feedback_shown and not st.session_state.chat_complete:

    #friendly prompt to start conversation with user
    st.info(
        """
        Start by introducing yourself.
        """,
        icon = "👋"
    )

    client = OpenAI(api_key=st.secrets["OPENAI_API_KEY"])

    if "openai_model" not in st.session_state:
        st.session_state["openai_model"] = "gpt-4o"

    #checks if messages list is empty
    if not st.session_state.messages:
        st.session_state.messages = [{
            "role": "system",
            "content": (f"You are an HR executive that interviews an interviewee called {st.session_state['name']} "
                        f"with experience {st.session_state['experience']} and skills {st.session_state['skills']}. "
                        f"You should interview them for the position {st.session_state['level']} {st.session_state['position']} "
                        f"at the company {st.session_state['company']}.")
        }]

    #to display all the messages except for system messages
    for message in st.session_state.messages:
        if message["role"] != "system":
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

    #input only accepted if user message count is below 5
    if st.session_state.user_message_count < 5:
        #waits for user to input message and displays it using markdown
        if prompt := st.chat_input("Your answer.", max_chars = 1000):
            st.session_state.messages.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)

            #ensure chatbot stops responding after 4 user messages
            if st.session_state.user_message_count < 4:
                # waits for AI to input message and displays it using markdown
                with st.chat_message("assistant"):
                    stream = client.chat.completions.create(
                        model=st.session_state["openai_model"],
                        messages=[
                            {"role": m["role"], "content": m["content"]}
                            for m in st.session_state.messages
                        ],
                        stream=True,
                    )
                    response = st.write_stream(stream)
                st.session_state.messages.append({"role": "assistant", "content": response})

            st.session_state.user_message_count += 1

    #check if interview is complete to prevent further input
    if st.session_state.user_message_count >= 5:
        st.session_state.chat_complete = True

#display button only after chat is complete and feedback not yet shown
if st.session_state.chat_complete and not st.session_state.feedback_shown:
    if st.button("Get Feedback", on_click=show_feedback):
        st.write("Fetching feedback...")

if st.session_state.feedback_shown:
    st.subheader("Feedback")

    conversation_history = "\n".join([f"{msg['role']}: {msg['content']}" for msg in st.session_state.messages])
    #setup another model to serve as the evaluator
    feedback_client = OpenAI(api_key=st.secrets["OPENAI_API_KEY"])

    feedback_completion = feedback_client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": """You are a helpful tool that provides feedback on an interview performance.
            Before the feedback give a score of 1 to 10.
            Follow this format:
            Overall score: //Your score
            Feedback: //Here you put your feedback  
            Give only the feedback do not ask any additional questions.
            """},
            {"role": "user", "content": f"This is the interview you need to evaluate. Keep in mind that you are only a tool. "
                                        f"and you shouldn't engage in conversation: {conversation_history}"}
        ]
    )
    # Extract first message generated by the new model from the list
    st.write(feedback_completion.choices[0].message.content)

    # Allow user to restart interview by clicking button which refreshes the page
    if st.button("Restart Interview", type="primary"):
        streamlit_js_eval(js_expressions="parent.window.loaction.reload()")