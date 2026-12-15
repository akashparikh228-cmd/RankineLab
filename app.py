            if i>=3:finish(6,"All three operating-shift checkpoints passed.")
            title,power,flow,eff=phases[i];st.progress(i/3,text=f"SHIFT {i+1}/3 · {title.upper()}")
            passed=(r.net_power_mw>=power and x.flow_kg_s<=flow) if power is not None else (r.efficiency>=eff and x.flow_kg_s<=flow and dry)
            st.write(f"{title}: "+(f"Power ≥ {power} MW" if power is not None else "Efficiency ≥ 36% and acceptable exhaust")+f"; steam flow ≤ {flow} kg/s.")
            if st.button("APPROVE SHIFT",type="primary"):
                if passed:
                    st.session_state.shift+=1
                    if st.session_state.shift==3:finish(6,"All three operator shifts completed.")
                    st.rerun()
                else:st.error("The current settings do not pass.")

# ============================================================
# FIVE INVESTIGATIONS
# ============================================================
elif page=="Investigations":
    heading("UNIT 05 / PARAMETRIC INVESTIGATIONS","EXPERIMENT WITH STEAM","Five operating studies, full thermodynamic curves, and downloadable datasets.")
    with st.expander("Adjust Current Plant reference",expanded=False):controls()
    basis=st.radio("Reference",("Baseline","Current Plant"),horizontal=True)
    name=st.selectbox("Investigation",list(STUDIES));field,low,high,unit=STUDIES[name]
    base=Settings() if basis=="Baseline" else st.session_state.settings
    df=pd.DataFrame(sweep(base,field,low,high,25))
    for c in ("input","efficiency_pct","net_power_mw","exit_quality"):df[c]=pd.to_numeric(df[c],errors="coerce")
    valid=df["status"].eq("OK");n=int((valid & df["efficiency_pct"].notna() & df["net_power_mw"].notna()).sum())
    st.metric("VALID OPERATING POINTS",f"{n}/25")
    if n<25:st.warning("Invalid points are excluded from curves; see Calculation Status.")
    if (valid & df["exit_quality"].isna()).any():st.info("Exhaust quality is undefined in superheated states; the quality plot omits those points.")
    def graph(y,label,color,axis):
        fig=go.Figure();fig.add_scatter(x=df["input"],y=df[y].where(valid),mode="lines+markers",connectgaps=False,line=dict(color=color,width=3),marker=dict(size=7))
        if y=="exit_quality":fig.add_hline(y=.85,line_dash="dash",line_color="#ffbd81",annotation_text="Quality caution = 0.85")
        fig.update_layout(title=label,showlegend=False);fig.update_xaxes(title=f"{name} ({unit})");fig.update_yaxes(title=axis)
        return plot_style(fig,360)
    a,b=st.columns(2)
    a.plotly_chart(graph("efficiency_pct","Thermal efficiency","#ff9f65","Efficiency (%)"),use_container_width=True)
    b.plotly_chart(graph("net_power_mw","Net power","#5bc6fb","Power (MW)"),use_container_width=True)
    st.plotly_chart(graph("exit_quality","Turbine exhaust quality","#69efd1","Vapor quality"),use_container_width=True)
    readable=df.rename(columns={"input":name+" ("+unit+")","efficiency_pct":"Thermal Efficiency (%)","net_power_mw":"Net Power (MW)","exit_quality":"Turbine Exhaust Quality","net_work_kj_kg":"Specific Net Work (kJ/kg)","heat_in_mw":"Boiler Heat Input (MW)","energy_residual":"Energy Residual (kJ/kg)","status":"Calculation Status"})
    st.dataframe(readable.round(4),hide_index=True,use_container_width=True)
    st.download_button("Download this study CSV",readable.to_csv(index=False),field+"_study.csv","text/csv")
    zbuf=io.BytesIO()
    with ZipFile(zbuf,"w",ZIP_DEFLATED) as zipfile:
        for lab,(f,lo,hi,u) in STUDIES.items():zipfile.writestr(f+"_study.csv",pd.DataFrame(sweep(base,f,lo,hi,25)).to_csv(index=False))
    st.download_button("Download all five studies ZIP",zbuf.getvalue(),"rankinelab_5_studies.zip","application/zip")

# ============================================================
# COMPONENT LESSONS
# ============================================================
elif page=="Engineering Lessons":
    heading("UNIT 06 / COMPONENT TRAINING","WHAT HAPPENS INSIDE?","Inspect the four components, then connect their behavior to the first law.")
    scene_widget()
    name=st.selectbox("Choose the machine",PARTS,key="selected")
    path,formula,desc=LESSONS[name]
    st.subheader(f"{name.upper()} · STATES {path}")
    st.write(desc);st.latex(formula)
    st.info("Thermodynamic model: actual machinery efficiency is applied at the pump and turbine. The animation is educational, not a transient fluid simulation.")

# ============================================================
# COMPARE TWO OPERATING POINTS
# ============================================================
elif page=="Scenario Lab":
    heading("UNIT 07 / STRATEGY STUDIO","COMPARE TWO POWER PLANTS","Separate changes in throughput from changes in thermodynamic efficiency.")
    a,b=st.columns(2)
    if a.button("Save Current as A"):st.session_state.case_a=x;st.rerun()
    if b.button("Save Current as B"):st.session_state.case_b=x;st.rerun()
    opts={"Saved A":st.session_state.case_a,"Saved B":st.session_state.case_b,"Baseline":Settings(),"High Performance":Settings(12000,5,600,50,.85,.85),"Ideal Components":replace(Settings(),turbine_eff=1.,pump_eff=1.)}
    case_a=a.selectbox("Scenario A",list(opts),index=0);case_b=b.selectbox("Scenario B",list(opts),index=1)
    sa,sb=opts[case_a],opts[case_b];ra,rb=solve(sa),solve(sb)
    rows=[("Net Power (MW)",ra.net_power_mw,rb.net_power_mw),("Thermal Efficiency (%)",ra.efficiency*100,rb.efficiency*100),("Specific Net Work (kJ/kg)",ra.net_work,rb.net_work),("Steam Flow (kg/s)",sa.flow_kg_s,sb.flow_kg_s),("Heat Input (MW)",ra.heat_in_mw,rb.heat_in_mw)]
    st.dataframe(pd.DataFrame([{"Metric":label,"Case A":v1,"Case B":v2,"Change (%)":100*(v2-v1)/v1 if v1 else None} for label,v1,v2 in rows]).round(3),hide_index=True,use_container_width=True)
    for label,y in (("Net Power (MW)",[ra.net_power_mw,rb.net_power_mw]),("Efficiency (%)",[ra.efficiency*100,rb.efficiency*100])):
        fig=go.Figure(go.Bar(x=["A","B"],y=y,marker_color=["#54baf4","#ffac6e"],text=[f"{v:.2f}" for v in y],textposition="outside"));fig.update_layout(title=label)
        st.plotly_chart(plot_style(fig,300),use_container_width=True)

# ============================================================
# HISTORICAL STORY MODE — FIRST TURBINE POWER STATIONS
# ============================================================
elif page=="History: Steam Age":
    heading("HISTORY MODE / NEWCASTLE · 1890","THE CITY THAT RAN ON STEAM","Follow the real engineering transition from steam engines to electric-generating turbines.")
    chapters=[
        ("1884 · A NEW KIND OF MACHINE","Charles Parsons developed an experimental steam turbine-generator in 1884. Compared with reciprocating engines, rotating turbines offered another approach to converting steam energy into mechanical and electrical output.","TURBINE"),
        ("1889 · BRING ELECTRICITY TO THE CITY","Parsons helped establish the Newcastle and District Electric Lighting Company in 1889. Commercial electric service required a reliable system: heat supply, steam expansion, and heat rejection had to work together.","BOILER"),
        ("1890 · FORTH BANKS POWER STATION","Forth Banks Power Station opened in Newcastle in 1890 and is recognized as an early landmark in using steam-turbine generators for public electricity supply. Imagine commissioning that equipment and watching a new urban electricity system come online.","GENERATOR"),
        ("WHAT THE RANKINE CYCLE EXPLAINS","Our modern four-state model follows the same fundamental energy path: pump → boiler → turbine → condenser. But its 8 MPa, 480°C reference conditions are modern teaching parameters, NOT documented operating conditions at Forth Banks.","RANKINE CYCLE"),
        ("YOUR TURN · A MODERN ENGINEER","Return to the simulator to change pressure, superheat, or flow, then inspect the turbine. Engineers still balance power, efficiency and operating constraints—a problem rooted in the earliest steam-electric systems.","SIMULATE"),
    ]
    index=st.session_state.story_step
    st.progress((index+1)/len(chapters),text=f"CHAPTER {index+1} / {len(chapters)}")
    title,description,topic=chapters[index]
    st.html(f'<div class="info-card" style="padding:26px"><div class="kicker">THE STEAM AGE / INTERACTIVE STORY</div><h2 style="font-size:38px;margin:12px 0">{title}</h2><p style="font-size:16px;line-height:1.9;max-width:870px">{description}</p></div>')
    if index==3:
        st.latex(r"\eta_{th}=\frac{(h_3-h_4)-(h_2-h_1)}{h_3-h_2}")
        b=solve(Settings());a,c=st.columns(2);a.metric("MODERN TEACHING MODEL",f"{b.net_power_mw:.3f} MW");c.metric("MODERN THERMAL EFFICIENCY",f"{100*b.efficiency:.3f}%")
    if index==4:
        if st.button("OPEN THE INTERACTIVE PLANT →",type="primary",use_container_width=True):jump("Plant Simulator")
    left,right=st.columns(2)
    if left.button("← PREVIOUS CHAPTER",disabled=index==0,use_container_width=True):st.session_state.story_step-=1;st.rerun()
    if right.button("NEXT CHAPTER →",disabled=index==len(chapters)-1,use_container_width=True):st.session_state.story_step+=1;st.rerun()
    st.caption("Historical references: Newcastle City Council's Sitelines (Forth Banks); Co-Curate / Newcastle University (Forth Banks Power Station); Science Museum Group (Parsons' 1884 experimental turbine-generator). Historical illustration is a narrative interpretation, not a reconstruction of Forth Banks equipment.")
    st.markdown("[Newcastle Forth Banks history](https://co-curate.ncl.ac.uk/forth-banks-power-station/) · [Parsons' steam turbine, Science Museum](https://collection.sciencemuseumgroup.org.uk/objects/co51109/parsons-steam-turbine-generator-1884-engines-steam-engines-generators-turbines)")

# ============================================================
# ENGINEERING VERIFICATION
# ============================================================
else:
    heading("UNIT 09 / MODEL VALIDATION","TRUST THE PHYSICS","Numerical checks distinguish the verified thermodynamic engine from the illustrative 3D display.")
    h=[v.enthalpy_kj_kg for v in r.states]
    ideal=solve(replace(x,turbine_eff=1.,pump_eff=1.))
    trec=(h[2]-h[3])/(h[2]-r.turbine_isentropic_h)
    prec=(r.pump_isentropic_h-h[0])/(h[1]-h[0])
    checks=[("First-law energy closure",abs(r.energy_residual)<1e-7,r.energy_residual),("Turbine efficiency recovery",abs(trec-x.turbine_eff)<1e-7,trec),("Pump efficiency recovery",abs(prec-x.pump_eff)<1e-7,prec),("Below Carnot bound",r.efficiency<r.carnot_limit,r.carnot_limit),("Ideal machine efficiency no worse",ideal.efficiency+1e-8>=r.efficiency,ideal.efficiency)]
    st.dataframe(pd.DataFrame([{"Check":name,"Status":"PASS" if ok else "REVIEW","Value":value} for name,ok,value in checks]).round(9),hide_index=True,use_container_width=True)
    st.success("Internal checks passed") if all(ok for _,ok,_ in checks) else st.error("Review a failed internal check")
    refs=pd.DataFrame(if97_reference_checks());st.subheader("Published IF97 property points");st.dataframe(refs.round(7),hide_index=True,use_container_width=True)
    if refs["PASS"].all():st.success("Published property-point comparisons passed")
    base=solve(Settings());a,b=st.columns(2);a.metric("Baseline power",f"{base.net_power_mw:.3f} MW");b.metric("Baseline efficiency",f"{100*base.efficiency:.3f}%")
    st.info("Assumptions: steady flow, water working fluid, no pressure losses in heat exchangers, idealized energy transfers except prescribed pump/turbine efficiencies. Three.js equipment and particles are illustrative rather than CFD or calibrated machinery geometry.")

st.html('<div style="padding:17px 0 0;border-top:1px solid #2b5265;margin-top:28px;font-size:11px;color:#88b5c8">RANKINELAB 5 · AME 310 · USC · IMMERSIVE STEAM POWER ENGINEERING</div>')
