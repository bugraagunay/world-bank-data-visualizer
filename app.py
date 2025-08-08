import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
from pathlib import Path

# --- Page and Database Path Configuration ---
st.set_page_config(page_title="World Bank Data Visualizer", layout="wide")
DB_PATH = Path(__file__).with_name("income.db")

# --- Database Connection ---
@st.cache_resource
def get_db_connection():
    """Establishes a persistent connection to the SQLite database."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn

# --- Data Loading ---
@st.cache_data(ttl=600)
def load_data(query, params=None):
    """Loads data from the database, returns a serializable DataFrame."""
    conn = get_db_connection()
    df = pd.read_sql_query(query, conn, params=params)
    return df

@st.cache_data(ttl=600)
def get_filter_options():
    """Fetches distinct, serializable values for filters from the database."""
    countries_df = load_data("SELECT DISTINCT Country FROM income_data ORDER BY Country")
    years_df = load_data("SELECT DISTINCT CAST(Year AS INT) AS Year FROM income_data ORDER BY Year")
    
    conn = get_db_connection()
    table_info = pd.read_sql_query("PRAGMA table_info(income_data)", conn)
        
    excluded_columns = {'Country', 'economic_group', 'EM and Developed Markets', 'Code', 'code-2', 'Year'}
    datasets = [col['name'] for col in table_info.to_dict('records') if col['name'] not in excluded_columns]
    
    return countries_df['Country'].tolist(), datasets, years_df['Year'].tolist()

# --- Main App ---
st.title("World Bank Data Visualizer")

# --- Sidebar Filters ---
countries, datasets, years = get_filter_options()

with st.sidebar:
    st.header("Filters")
    
    default_countries = [countries[0]] if countries else []
    selected_countries = st.multiselect("Countries", countries, default=default_countries)
    
    selected_dataset = None
    if datasets:
        selected_dataset = st.selectbox("Dataset", datasets)
    else:
        st.warning("No datasets found in the database.")

    selected_years = None
    if years:
        min_year, max_year = min(years), max(years)
        selected_years = st.slider("Years", min_year, max_year, (min_year, max_year))
    else:
        st.warning("No years found in the database.")

# --- Data Fetching and Filtering ---
if selected_countries and selected_dataset and selected_years:
    start_year, end_year = selected_years
    query = f'''
        SELECT 
            Country, 
            "economic_group" as "Income Group", 
            "EM and Developed Markets", 
            CAST(Year AS INT) AS Year, 
            "{selected_dataset}" as Value
        FROM income_data
        WHERE Country IN ({', '.join('?' * len(selected_countries))})
        AND Year BETWEEN ? AND ?
        ORDER BY Country, Year
    '''
    params = selected_countries + [start_year, end_year]
    
    filtered_df = load_data(query, params)
    filtered_df['Dataset'] = selected_dataset

    if not filtered_df.empty:
        st.subheader("Filtered Data")
        pivot_df = filtered_df.pivot_table(index='Year', columns='Country', values='Value', aggfunc='first')
        st.dataframe(pivot_df)

        st.subheader("Data Chart")
        fig = px.line(
            filtered_df,
            x='Year',
            y='Value',
            color='Country',
            markers=True,
            title=f"{selected_dataset} over Time",
            hover_name='Country'
        )
        fig.update_traces(
            hovertemplate='<b>%{hovertext}</b><br>Year: %{x}<br>Value: %{y}<extra></extra>'
        )
        st.plotly_chart(fig, use_container_width=True)

        csv = filtered_df.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="Download data as CSV",
            data=csv,
            file_name=f'{selected_dataset}_data.csv',
            mime='text/csv',
        )
    else:
        st.info("No data available for the selected filters.")
else:
    st.info("Please select countries, a dataset, and a year range to visualize data.")