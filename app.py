import streamlit as st
import pandas as pd
import sqlite3
from datetime import date

# --- DATABASE SETUP ---
def get_connection():
    return sqlite3.connect('hotel_data.db', check_same_thread=False)

def init_db():
    conn = get_connection()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS rooms 
                 (room_no TEXT PRIMARY KEY, type TEXT, status TEXT, price REAL)''')
    c.execute('''CREATE TABLE IF NOT EXISTS bookings 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, guest_name TEXT, 
                  room_no TEXT, checkin_date TEXT, checkout_date TEXT)''')
    
    c.execute("SELECT COUNT(*) FROM rooms")
    if c.fetchone()[0] == 0:
        rooms = [('101', 'Luxury Single', 'Available', 1200.0),
                 ('201', 'Presidential Suite', 'Available', 4500.0),
                 ('301', 'Executive Double', 'Available', 2200.0)]
        c.executemany("INSERT INTO rooms VALUES (?,?,?,?)", rooms)
        conn.commit()
    conn.close()

init_db()

# --- AUTHENTICATION LOGIC ---
if 'logged_in' not in st.session_state:
    st.session_state['logged_in'] = False
    st.session_state['role'] = None

def logout():
    st.session_state['logged_in'] = False
    st.session_state['role'] = None
    st.rerun()

# --- LOGIN SCREEN ---
if not st.session_state['logged_in']:
    st.set_page_config(page_title="Grand Horizon Login", page_icon="🔑")
    st.title("🏨 Grand Horizon Portal")
    
    tab1, tab2 = st.tabs(["Guest/User Login", "Admin Login"])
    
    with tab1:
        st.info("Guest Access: No password required for demo.")
        if st.button("Enter as Guest"):
            st.session_state['logged_in'] = True
            st.session_state['role'] = 'user'
            st.rerun()
            
    with tab2:
        user = st.text_input("Admin Username")
        pwd = st.text_input("Password", type="password")
        if st.button("Admin Login"):
            if user == "admin" and pwd == "horizon123":
                st.session_state['logged_in'] = True
                st.session_state['role'] = 'admin'
                st.rerun()
            else:
                st.error("Invalid Admin Credentials")
    st.stop()

# --- MAIN APP (POST-LOGIN) ---
st.set_page_config(page_title="Grand Horizon Premium", layout="wide", page_icon="💎")

# UI Styling
st.markdown("""
    <style>
    .main { background-color: #0e1117; }
    h1 { color: #D4AF37; font-family: 'Garamond'; }
    [data-testid="stSidebar"] { background-color: #161b22 !important; }
    </style>
    """, unsafe_allow_html=True)

# Sidebar Navigation based on Role
st.sidebar.title(f"Welcome, {st.session_state['role'].upper()}")
if st.session_state['role'] == 'admin':
    menu = ["Dashboard", "Check-In", "Check-Out/Billing", "Room Management", "Analytics"]
else:
    menu = ["Dashboard", "Check-In"]

choice = st.sidebar.selectbox("Concierge Menu", menu)
if st.sidebar.button("Logout"):
    logout()

st.title("💎 Grand Horizon: Premium Management")

# --- SHARED FEATURE: DASHBOARD ---
if choice == "Dashboard":
    st.subheader("Elite Property Status")
    conn = get_connection()
    df_rooms = pd.read_sql("SELECT * FROM rooms", conn)
    conn.close()
    
    col1, col2 = st.columns(2)
    col1.metric("Available Suites", len(df_rooms[df_rooms['status'] == 'Available']))
    col2.metric("Peak Rate", f"${df_rooms['price'].max():,.2f}" if not df_rooms.empty else "$0.00")
    
    st.dataframe(df_rooms.style.format({"price": "${:,.2f}"}), use_container_width=True)

# --- SHARED FEATURE: CHECK-IN ---
elif choice == "Check-In":
    st.subheader("VIP Guest Registration")
    conn = get_connection()
    available_rooms = pd.read_sql("SELECT room_no FROM rooms WHERE status='Available'", conn)
    
    with st.form("Checkin Form"):
        name = st.text_input("Guest Name")
        room_list = available_rooms['room_no'].tolist() if not available_rooms.empty else ["No Rooms Available"]
        room_choice = st.selectbox("Assign Suite", room_list)
        d1 = st.date_input("Arrival", date.today())
        d2 = st.date_input("Departure", date.today())
        
        if st.form_submit_button("Confirm Reservation"):
            if name and room_choice != "No Rooms Available":
                c = conn.cursor()
                c.execute("INSERT INTO bookings (guest_name, room_no, checkin_date, checkout_date) VALUES (?,?,?,?)",
                          (name, room_choice, str(d1), str(d2)))
                c.execute("UPDATE rooms SET status='Occupied' WHERE room_no=?", (room_choice,))
                conn.commit()
                st.success(f"Welcome, {name}. Suite {room_choice} is reserved.")
                st.rerun()
            else:
                st.error("Please provide a name and ensure a room is available.")
    conn.close()

# --- ADMIN ONLY: ROOM MANAGEMENT ---
elif choice == "Room Management" and st.session_state['role'] == 'admin':
    st.subheader("Portfolio Expansion")
    col1, col2 = st.columns(2)
    with col1:
        r_no = st.text_input("New Suite Number")
    with col2:
        r_price = st.number_input("Nightly Rate ($)", min_value=100.0, value=1500.0)
    
    if st.button("Add Suite"):
        if r_no:
            conn = get_connection()
            c = conn.cursor()
            try:
                c.execute("INSERT INTO rooms VALUES (?, 'Premium Suite', 'Available', ?)", (r_no, r_price))
                conn.commit()
                st.success(f"Suite {r_no} added.")
            except sqlite3.IntegrityError:
                st.error("This Room Number already exists.")
            conn.close()
        else:
            st.warning("Please enter a Room Number.")

# --- ADMIN ONLY: CHECK-OUT/BILLING ---
elif choice == "Check-Out/Billing" and st.session_state['role'] == 'admin':
    st.subheader("Guest Departure")
    conn = get_connection()
    occ_rooms = pd.read_sql("SELECT room_no FROM rooms WHERE status='Occupied'", conn)
    
    if not occ_rooms.empty:
        room_to_clear = st.selectbox("Select Room to Checkout", occ_rooms['room_no'])
        if st.button("Finalize Billing"):
            c = conn.cursor()
            c.execute("UPDATE rooms SET status='Available' WHERE room_no=?", (room_to_clear,))
            c.execute("DELETE FROM bookings WHERE room_no=?", (room_to_clear,))
            conn.commit()
            st.balloons()
            st.success(f"Checkout Complete for Room {room_to_clear}.")
            st.rerun()
    else:
        st.info("All suites are currently vacant.")
    conn.close()

# --- ADMIN ONLY: ANALYTICS ---
elif choice == "Analytics" and st.session_state['role'] == 'admin':
    st.subheader("Revenue Insights")
    conn = get_connection()
    df = pd.read_sql("SELECT type, price FROM rooms", conn)
    conn.close()
    
    if not df.empty:
        # We set 'type' as the index so Streamlit labels the chart correctly
        chart_data = df.set_index('type')
        # Using bar_chart instead of line_chart for better categorical visualization
        st.bar_chart(chart_data)
    else:
        st.warning("No data found for analytics.")