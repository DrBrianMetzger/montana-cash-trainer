import streamlit as st
from helena_bot import HelenaLimpCaller
from helena_isolation import run

def render_helena_experiment():
    import inspect as _mct_helena_inspect
    _mct_helena_caller = _mct_helena_inspect.currentframe().f_back
    _mct_helena_widget_prefix = (
        f"mct_helena_{_mct_helena_caller.f_code.co_filename}_{_mct_helena_caller.f_lineno}"
    )
    st.subheader('Helena isolation-raise experiment · research preview')
    st.warning('Showdown-only proxy, NOT validated full-hand EV. Assumes hero always has AKo, a single limper, no postflop betting, fixed $2 rake, and random opponent hole cards. $800 cap not reached in these spots. House rake timing and cap procedures remain unverified.')
    st.caption('Observed qualitatively: wide limp-calling, occasional top-pair donk leads. All numerical rates below are defaults, not measured Helena frequencies.')
    profile=st.selectbox('Limp-caller version',['tighter','baseline','stickier'], key=f"{_mct_helena_widget_prefix}_1")
    p=HelenaLimpCaller(profile)
    st.write({'Limp frequency (assumed)':p.limp_probability,'Call $10 (assumed)':round(p.call_probability(10),3),'Call $14 (assumed)':round(p.call_probability(14),3),'Call $18 (assumed)':round(p.call_probability(18),3),'Top-pair donk (assumed)':p.top_pair_donk})
    n=st.number_input('Paired isolation opportunities per variant',min_value=20,max_value=3000,value=300,step=100, key=f"{_mct_helena_widget_prefix}_2")
    seed=st.number_input('Random seed',min_value=0,value=42,step=1, key=f"{_mct_helena_widget_prefix}_3")
    if st.button('Run paired $10 / $14 / $18 comparison',key='helena_run'):
        with st.spinner('Evaluating paired deals'):
            rows=run(int(n),int(seed))
        st.dataframe(rows,hide_index=True,use_container_width=True)
        st.caption('HU% denominator = qualifying isolation opportunities, not all dealt hands. Net is dollars per opportunity after assumed $2 rake. Paired 95% intervals are normal approximations to seed-paired differences versus $10, not full-hand poker EV.')
