import streamlit as st
from population_lab import render_population_lab
from pluribus_trainer import render_pluribus_trainer
st.set_page_config(page_title='MCT 1.8 Lab',layout='wide')
st.title('MCT | Montana Cash Trainer')
mode=st.sidebar.radio('Training mode',['Population Lab','Pluribus Replay'])
if mode=='Population Lab':render_population_lab()
else:render_pluribus_trainer()
