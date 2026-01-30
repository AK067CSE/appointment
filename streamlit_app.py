"""
STREAMLIT UI  Emoji-Rich Formatting
Perfectly renders agent responses with visual hierarchy
"""
import streamlit as st
from datetime import datetime
import json
import os
from pathlib import Path
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import agent and tools
from agent import process_user_query, session_manager
from utils import format_wander_response

def init_session_state():
    """Initialize Streamlit session state"""
    if 'messages' not in st.session_state:
        st.session_state.messages = []
    if 'session_manager' not in st.session_state:
        st.session_state.session_manager = session_manager

def render_response(text: str) -> str:
    """Render response with Wander.txt emoji-rich formatting"""
    return format_wander_response(text)

def display_in_streamlit():
    """Main Streamlit UI rendering function"""
    # Initialize session
    init_session_state()
    
    # Wander.txt Style Header
    st.markdown("""
    <div style="text-align: center; padding: 2rem; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); border-radius: 15px; color: white; margin-bottom: 2rem;">
        <h1>🤖 AI Booking Assistant</h1>
        <p>Single-Agent Architecture with Multiple Tools • Wander.txt Excellence Pattern</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Chat interface with emoji-rich formatting
    for message in st.session_state.messages:
        if message["role"] == "user":
            st.markdown(f"""
            <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 1rem; border-radius: 15px 15px 5px 15px; margin: 1rem 0; margin-left: 20%;">
                <strong>You:</strong> {message["content"]}
            </div>
            """, unsafe_allow_html=True)
        else:
            # Wander.txt Pattern: Preserve ALL emoji formatting
            formatted_response = render_response(message["content"])
            st.markdown(f"""
            <div style="background: white; color: #333; padding: 1.5rem; border-radius: 15px 15px 15px 5px; margin: 1rem 0; margin-right: 20%; border-left: 4px solid #667eea; line-height: 1.6;">
                {formatted_response}
            </div>
            """, unsafe_allow_html=True)
    
    # User input with quick actions (Wander.txt Pattern)
    col1, col2 = st.columns([3, 1])
    with col1:
        user_input = st.chat_input("Type your booking request...", key="user_input")
    with col2:
        st.markdown("### ⚡ Quick Actions")
        if st.button("📅 Check Availability", use_container_width=True):
            user_input = "Check availability for tomorrow"
        if st.button("✅ Book Appointment", use_container_width=True):
            user_input = "Book appointment for tomorrow at 2pm"
        if st.button("❌ Cancel Appointment", use_container_width=True):
            user_input = "Cancel my appointment"
    
    # Process input with tool orchestration
    if user_input:
        # Add user message
        st.session_state.messages.append({"role": "user", "content": user_input})
        
        # Wander.txt Pattern: Show tool orchestration visually
        with st.spinner("🤖 Orchestrating tools..."):
            # Process through single agent
            response = process_user_query(user_input)
            
            # Wander.txt Pattern: Format response with emoji hierarchy
            formatted_response = render_response(response)
            
            # Add assistant message
            st.session_state.messages.append({"role": "assistant", "content": formatted_response})
            st.rerun()
    
    # Sidebar with session info
    with st.sidebar:
        st.markdown("## 📊 Session Info")
        appointments = session_manager.get_all_appointments()
        st.info(f"Appointments: {len(appointments)}")
        st.info(f"Messages: {len(st.session_state.messages)}")
        
        if st.button("🗑️ Clear Conversation", type="secondary"):
            st.session_state.messages = []
            session_manager.clear_session()
            st.rerun()
        
        st.markdown("---")
        st.markdown("### 💡 Example Queries")
        examples = [
            "Check availability for tomorrow",
            "Book for John Doe at john@example.com, 555-1234 for tomorrow at 2pm",
            "Cancel my appointment",
            "Show my appointments",
            "Reschedule to Friday at 3pm"
        ]
        for example in examples:
            if st.button(f"💬 {example}", key=f"ex_{example}"):
                st.session_state.messages.append({"role": "user", "content": example})
                response = process_user_query(example)
                st.session_state.messages.append({"role": "assistant", "content": render_response(response)})
                st.rerun()

# Entry point for Streamlit
if __name__ == "__main__":
    display_in_streamlit()