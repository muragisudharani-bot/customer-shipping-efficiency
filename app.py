import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px



#page configuration
st.set_page_config(
    page_title="Shipping Route efficiency dashboard",
    layout="wide"
)

st.title("Factory to customer shipping route efficiency")
st.markdown("Interactive logistics dashboard analyzing route performance, regional congestion and shipping method efficiency.")


#2 data loading & preparation

st.cache_data
def load_data():
    #Replace 'shipping_data.csv' with your actual dataset path
    df=pd.read_csv(r"E:\unifiedproject\Nassau Candy Distributor.csv") 


    #Ensure date columns are parsed properly(adjust column names if needed)
    df['Order Date']=pd.to_datetime(df['Order Date'],dayfirst=True)
    df['Ship Date']=pd.to_datetime(df['Ship Date'],dayfirst=True)
    df['Customer ID']=df['Customer ID'].astype(object)

    #calculate lead time if not already in csv
    if "lead_time_days" not in df.columns:
        df['lead_time_days']=(df['Ship Date']-df['Order Date']).dt.days

    #Create Route column if not already present
    if "Route" not in df.columns and "Division" in df.columns:
        df['Route']=df['Division']+'->'+df['State/Province']

    return df
df=load_data()
State={
    'Texas':'tx', 'Illinois':'il', 'Pennsylvania':'pe', 'Kentucky':'ke', 'Georgia':'ge',
    'California':'ca', 'Virginia':'vi', 'Delaware':'dw', 'South Carolina':'sc', 'Ohio':'oh',
    'Louisiana':'lo', 'Oregon':'or', 'Arizona':'ar', 'Arkansas':'ak', 'Michigan':'mi',
    'Tennessee':'te', 'Florida':'fl', 'Ontario':'ot', 'Indiana':'in', 'Nevada':'ne',
    'South Dakota':'sd', 'New York':'ny', 'Wisconsin':'wi', 'Washington':'wa',
    'New Jersey':'nj', 'Missouri':'ms', 'North Carolina':'nc', 'Colorado':'cl', 'Alberta':'al',
    'Utah':'ut', 'Minnesota':'mn', 'Mississippi':'mp', 'Iowa':'iw', 'New Mexico':'nm',
    'Massachusetts':'mh', 'Alabama':'aa', 'Idaho':'ih', 'Montana':'mt', 'Maryland':'ml',
    'Connecticut':'co', 'New Hampshire':'nh', 'British Columbia':'bc', 'Quebec':'qu',
    'Nova Scotia':'ns', 'Oklahoma':'ok', 'Nebraska':'nb', 'Maine':'me', 'Kansas':'ka',
    'Rhode Island':'rs', 'Newfoundland and Labrador':'nl', 'New Brunswick':'nw',
    'Prince Edward Island':'ei', 'District of Columbia':'dc', 'Vermont':'ve',
    'Manitoba':'mt', 'Saskatchewan':'ss', 'Wyoming':'wy', 'North Dakota':'nk',
    'West Virginia':'wv'
}
st.sidebar.header("Dashboard Filters")

#Filter 1: Data Range Filter
min_date=df["Order Date"].min().date()
max_date=df["Order Date"].max().date()
date_range=st.sidebar.date_input(
    "date range Filter",
    value=(min_date,max_date),
    min_value=min_date,
    max_value=max_date
)

#Filter 2:Region/State selector
regions=sorted(df["Region"].dropna().unique())
selected_regions=st.sidebar.multiselect("select Region",regions,default=regions)

available_states=sorted(df[df["Region"].isin(selected_regions)]["State/Province"].dropna().unique())
selected_states=st.sidebar.multiselect("Select state",available_states,default=available_states)

#filter 3:ship mode filter
ship_modes=sorted(df["Ship Mode"].dropna().unique())
selected_modes=st.sidebar.multiselect("ship mode filter",ship_modes,default=ship_modes)


#filter 4:lead-time Threshold slider
max_it=int(df["lead_time_days"].max())
lead_time_threshold=st.sidebar.slider(
    "lead-time SLA Threshold(Days)",
    min_value=1,
    max_value=max(max_it,10),
    value=5,
    help='Shipments exceeding this number of days are flagged as delayed.'
)

#apply filters
if len(date_range)==2:
    start_date,end_date=date_range
    mask=(
        (df["Order Date"].dt.date>=start_date)&
        (df["Order Date"].dt.date<=end_date)&
        (df['Region'].isin(selected_regions))&
        (df['State/Province'].isin(selected_states))&
        (df["Ship Mode"].isin(selected_modes))
    )
    filtered_df=df[mask].copy()
else:
    filtered_df=df.copy()


#Dynamic Sla column based on slider
filtered_df["on_time_sla"]=filtered_df['lead_time_days']<=lead_time_threshold

#top KPI summary row
col1,col2,col3,col4=st.columns(4)
col1.metric("Total shipments",f"{len(filtered_df):,}")
col2.metric("Avg lead time",f"{filtered_df["lead_time_days"].mean():.2f}days")
col3.metric("SLA Hit Rate",f"{filtered_df['on_time_sla'].mean()*100:.1f}%")
col4.metric("delayed shipments",f"{(~filtered_df['on_time_sla']).sum():,}")

st.divider()

#4.Route efficiency overview
st.header("1.Route efficiency overview")
r_col1,r_col2=st.columns([3,2])
route_summary=(
    filtered_df.groupby("Route")
    .agg(
               total_shipment=("lead_time_days",'count'),
               avg_lead_time=("lead_time_days",'mean'),
               sta_dev=("lead_time_days",'std'),
               sla_hit_rate_pact=("on_time_sla" ,lambda x:round(x.mean()*100,1))   
           )
           .round(2)
           .reset_index()
)
with r_col1:
    st.subheader("Average Lead Time by Route(Top 15 slowest)")
    top_routes=route_summary.sort_values("avg_lead_time",ascending=False).head(15)
    fig_route=px.bar(
        top_routes,
        x="Route",
        y="avg_lead_time",
        color="avg_lead_time",
        labels={"avg_lead_time":"avg lead time(Days)"}
    )
    fig_route.update_layout(xaxis_tickangle=-90)
    st.plotly_chart(fig_route,use_container_width=True)

with r_col2:
    st.subheader("Route Performance Leaderboard")
    leaderboard=route_summary.sort_values(
        by=["sla_hit_rate_pact","avg_lead_time"],ascending=[False,True]
    )
    st.dataframe(leaderboard,use_container_width=True,height=400)

st.divider()

#GEOGRAPHIC SHIPPING HEATMAP & BOTTLENECKS

st.header("2.Geographic shipping heatmap")
g_col1,g_col2=st.columns(2)

with g_col1:
    st.subheader("US Heatmap of Shipping Efficiency")
    state_map_df=(
        filtered_df.groupby("State/Province")
        .agg(
            Total_shipment=('lead_time_days','count'),
            avg_lead_time=("lead_time_days",'mean'),
            SLA_hit_rate_pct=('on_time_sla',lambda x:round(x.mean()*100,1))
        )
        .round(2)
        .reset_index()
    )
    state_map_df["Postal Code"]=state_map_df["State/Province"].map(State)

    fig_us_map=px.choropleth(
        state_map_df,
        locations="Postal Code",
        locationmode='USA-states',
        color="avg_lead_time",
        scope="usa",
        hover_name="State/Province",
        hover_data=["Total_shipment","SLA_hit_rate_pct"],
        labels={"avg_lead_time":"Avg lead Time(days)"}
    )
    st.plotly_chart(fig_us_map,use_container_width=True)

with g_col2:
    st.subheader("Regional Bottleneck Visualization")
    region_pivot=(
        filtered_df.pivot_table(
            index="Region",
            columns="Ship Mode",
            values="lead_time_days",
            aggfunc="mean"
        )
        .round(2)
    )
    fig_heatmap=px.imshow(
        region_pivot,
        text_auto=True,
        aspect="auto",
        labels=dict(x="Ship Mode",y="Region",color="avg_lead_time")
    )
    st.plotly_chart(fig_heatmap,use_container_width=True)

st.divider()

#6.SHIPPING METHOD & TIMELINE ANALYSIS
m_col1,m_col2=st.columns(2)

with m_col1:
    st.subheader("lead time comparison by shipping method")
    fig_box=px.box(
        filtered_df,
        x="Ship Mode",
        y="lead_time_days",
        color="Ship Mode",
        labels={"lead_time_days":"lead time(days)"}
    )
    fig_box.add_hline(
        y=lead_time_threshold,
        line_dash="dash",
        line_color="red",
        annotation_text=f"SLA Threshold({lead_time_threshold}d)"
    )
    st.plotly_chart(fig_box,use_container_width=True)

with m_col2:
     st.subheader("State-level Performance (Top15 by Volume)")
     top_states=state_map_df.sort_values("Total_shipment",ascending=False).head(15)   
     fig_state=px.bar(
        top_states,
        x="State/Province",
        y="avg_lead_time",
        color="SLA_hit_rate_pct",
        labels={"avg_lead_time":"average lead time(days)","sla_hit_rate_pact":'sla%'}
    )
     fig_state.update_layout(xaxis_tickangle=-90)
     st.plotly_chart(fig_state,use_container_width=True)

st.subheader("order-to-Shipment Timeline trend")
timeline_df=(
    filtered_df.set_index("Order Date")
    .resample("ME")
    .agg(
        Total_orders=('lead_time_days','count'),
        avg_lead_time=("lead_time_days",'mean'),
    )
    .reset_index()
)

fig_timeline=px.line(
    timeline_df,
    x="Order Date",
    y="avg_lead_time",
    markers=True,
    labels={'Order Date':'order month','avg_lead_time':'average lead time (days)'}
)
fig_timeline.add_hline(y=lead_time_threshold,line_dash="dash",line_color="red")
st.plotly_chart(fig_timeline,use_container_width=True)