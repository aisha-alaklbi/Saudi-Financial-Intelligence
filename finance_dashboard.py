"""Localized financial reporting views shared by Overview and Financial Indicators."""
from dataclasses import replace
from decimal import Decimal
from html import escape
import re

import pandas as pd
import plotly.express as px
import streamlit as st

import finance_store
from finance import (LABELS, SCALES, calculations, canonical, complete, decimal_value,
                     position_check, prior_period, validate)
from finance_demo import demo_records
from official_library import OFFICIAL, official_bundle
from localization import csv_bytes

KPI = ["Net profit","Total assets","Total liabilities","Total equity","Operating cash flow"]
RATIO_INPUTS = ("Net profit margin","Return on assets","Return on equity","Liabilities-to-assets")


def compact(r):
    value = Decimal(r.value) / SCALES.get(r.unit, (1,""))[0]
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def amount(r,t):
    return f"{compact(r)} {r.currency} · {t(r.unit)}" if r and r.value is not None else "—"


def reference(r,t):
    return f'{t(r.document)} · {t("Page")} {r.page}'


def select(label, options, key, t, all_option=False, default=0):
    options = list(options)
    if all_option:
        options.insert(0, "")
    if not options:
        return ""
    return st.selectbox(t(label),options,index=default,key=key,
                        format_func=lambda x:t(x) if x else t("All"))


def chart(data, title, t, key, x, y, color, kind="bar"):
    if not data:
        return
    st.markdown(f"**{t(title)}**")
    factory = px.line if kind == "line" else px.bar
    fig = factory(pd.DataFrame(data), x=x, y=y, color=color,
                  hover_name="reference" if "reference" in data[0] else None, labels={
        "period":t("Period"),"amount":t("Amount in currency units"),"series":t("Indicator"),"ratio":t("Percent"),
    }, color_discrete_sequence=["#087F68","#44678A","#A66A32","#7E6E98"],
                  **({"markers":True} if kind=="line" else {}))
    fig.update_layout(height=320,barmode="group",margin=dict(l=15,r=15,t=66,b=12),
                      legend=dict(orientation="h",y=1.05,yanchor="bottom",title_text=""),
                      font=dict(family="Noto Sans Arabic, sans-serif"),
                      separators=".,")
    st.plotly_chart(fig,key=key)


def evidence_panel(records, t, state, demo):
    with st.expander(t("Inspect and review evidence"),expanded=False):
        selected = st.selectbox(t("Source record"),records,key="finance-evidence",
            format_func=lambda r:f"{t(r.indicator)} · {r.period or '—'} · {reference(r,t)} · {r.original}")
        st.caption(f'{t(selected.status)} · {t(selected.method)} · {t(selected.scope) or "—"} · {t(selected.column) or "—"}')
        st.write(f'{t("Original indicator")}: {selected.label}')
        st.write(f'{t("Original value")}: {selected.original} · {selected.original_unit or "—"}')
        st.write(f'{t("Normalized value")}: {selected.value or "—"} {selected.currency}')
        if selected.restated:
            st.caption(t("Restated comparative figure"))
        if selected.correction:
            st.warning(t("Manually corrected") + " · " + selected.correction)
        st.markdown(f'<div class="source-text" dir="auto">{escape(selected.evidence)}</div>',unsafe_allow_html=True)
        if selected.url:
            st.link_button(t("Original disclosure"),selected.url)
        if demo:
            return
        with st.form(f"correction-{selected.id}"):
            value = st.text_input(t("Corrected value in stated units"),
                selected.original if not selected.correction else format(
                    Decimal(selected.value) / SCALES.get(selected.unit,(1,""))[0], "f"))
            a,b,c = st.columns(3)
            currency = a.text_input(t("Currency"),selected.currency,max_chars=3)
            period = b.text_input(t("Reporting period"),selected.period,help=t("Use YYYY-FY or YYYY-Q1 through YYYY-Q4."))
            units = ["",*SCALES,"per share"]
            unit = c.selectbox(t("Measurement unit"),units,index=units.index(selected.unit),
                               format_func=lambda v:t(v) if v else "—")
            a,b,c = st.columns(3)
            scopes = ["","Consolidated","Standalone"]
            statements = ["","Income statement","Financial position","Cash flow statement"]
            columns = ["","Current","Comparative"]
            scope = a.selectbox(t("Consolidation scope"),scopes,index=scopes.index(selected.scope),format_func=t)
            statement = b.selectbox(t("Statement type"),statements,index=statements.index(selected.statement),format_func=t)
            column = c.selectbox(t("Reporting column"),columns,index=columns.index(selected.column),format_func=t)
            note = st.text_input(t("Correction note"),selected.correction)
            reviewed = st.checkbox(t("I checked this figure and metadata against the source"),value=selected.reviewed)
            if st.form_submit_button(t("Save financial review")):
                number = decimal_value(value)
                if (number is None or not re.fullmatch(r"[A-Z]{3}",currency.upper()) or not unit or
                    not re.fullmatch(r"(?:19|20)\d{2}-(?:FY|Q[1-4])",period) or not scope or not statement or not column):
                    st.error(t("Enter a valid number, currency, period, unit, scope, statement and reporting column."))
                else:
                    candidate = replace(selected,value=str(number*SCALES.get(unit,(1,""))[0]),currency=currency.upper(),
                        unit=unit,period=period,scope=scope,statement=statement,column=column,reviewed=reviewed)
                    changes = any(getattr(candidate,k) != getattr(selected,k) for k in
                                  ("value","currency","unit","period","scope","statement","column"))
                    if changes and not note.strip():
                        st.error(t("Explain the source of the correction before saving."))
                    else:
                        finance_store.save(state,[replace(candidate,correction=note.strip() if changes else selected.correction)])
                        st.rerun()


def compare(records, anchor, t):
    columns = [r for r in records if r.company != anchor.company and
               (r.sector,r.currency,r.scope,r.period)==(anchor.sector,anchor.currency,anchor.scope,anchor.period)]
    if anchor.sector == "Unspecified" or not columns:
        st.info(t("Comparison requires a second company with the same sector, currency, period and scope."))
        return
    other = select("Compare company",sorted({r.company for r in columns}),"finance-peer",t)
    a = {r.indicator:r for r in records if (r.company,r.sector,r.currency,r.scope,r.period)==
         (anchor.company,anchor.sector,anchor.currency,anchor.scope,anchor.period)}
    b = {r.indicator:r for r in columns if r.company == other}
    data = []
    for name in sorted(a.keys() & b.keys()):
        if a[name].statement != b[name].statement:
            continue
        data.append({t("Indicator"):t(name),t(anchor.company):f"{Decimal(a[name].value):,} {a[name].currency}",
                     t(other):f"{Decimal(b[name].value):,} {b[name].currency}",
                     t("Source reference"):f"{reference(a[name],t)} | {reference(b[name],t)}"})
    for label, company, current in [("A",anchor.company,a),("B",other,b)]:
        preceding = {r.indicator:r for r in records if r.company == company and r.period == prior_period(anchor.period)
                     and (r.sector,r.currency,r.scope)==(anchor.sector,anchor.currency,anchor.scope)}
        ratios = {name:(value, refs) for name,value,_,refs in calculations(current,preceding)}
        if label == "A":
            first = ratios
        else:
            for name in first.keys() & ratios.keys():
                x,xrefs=first[name]
                y,yrefs=ratios[name]
                data.append({t("Indicator"):t(name),t(anchor.company):f"{x:.1f}%",t(other):f"{y:.1f}%",
                             t("Source reference"):" | ".join(dict.fromkeys(reference(r,t) for r in [*xrefs,*yrefs]))})
    if data:
        st.dataframe(pd.DataFrame(data),hide_index=True,width="stretch")
    else:
        st.info(t("No comparable indicators in this selection."))


def dashboard(state,t,page,overview=False):
    demo = state.dataset == "Synthetic demo"
    official = state.dataset == OFFICIAL
    if not demo:
        page = f"{page}-official" if official else f"{page}-uploads"
    all_records = validate(official_bundle()[0] if official else demo_records() if demo else finance_store.read(state))
    st.subheader(t("Financial dashboard") if overview else t("Structured financial analysis"))
    if demo:
        st.caption(t("Illustrative financial statements · fictional banks and figures"))
    if not all_records:
        st.info(t("Upload a financial statement in Document Center to extract and review figures."))
        return
    # Each filter retains stable business keys across locale changes.
    with st.expander(t("Dashboard filters")):
        field_row = st.columns(3)
        with field_row[0]:
            company = select("Company",sorted({r.company for r in all_records}),f"{page}-company",t)
        company_records = [r for r in all_records if r.company == company]
        with field_row[1]:
            year = select("Reporting year",sorted({r.period[:4] for r in company_records if r.period},reverse=True),f"{page}-year",t,True)
        with field_row[2]:
            periods = sorted({r.period for r in company_records if r.period and
                              (not year or r.period.startswith(year))},reverse=True)
            period_key = f"{page}-period"
            if 0 < len(periods) <= 4:
                period = st.radio(t("Reporting period"), periods, horizontal=True,key=period_key)
            else:
                period = select("Reporting period",periods,period_key,t)
        field_row = st.columns(3)
        with field_row[0]:
            document = select("Document",sorted({r.document for r in company_records}),f"{page}-document",t,True)
        with field_row[1]:
            statement = select("Statement type",sorted({r.statement for r in company_records if r.statement}),f"{page}-statement",t,True)
        with field_row[2]:
            currency = select("Currency",sorted({r.currency for r in company_records if r.currency}),f"{page}-currency",t,True)
        scoped = [r for r in company_records if (not document or r.document==document) and
                  (not statement or r.statement==statement) and (not currency or r.currency==currency)]
        scopes = sorted({r.scope for r in scoped if r.scope})
        scope = select("Consolidation scope",scopes,f"{page}-scope",t)
    scoped = [r for r in scoped if not scope or r.scope==scope or not r.scope]
    st.markdown(f'<div class="fin-source">{escape(t(company))} · <bdi dir="ltr">{escape(period or t("Period unavailable"))}</bdi>'
                + (f' · {escape(t(scope))}' if scope else "") + "</div>",unsafe_allow_html=True)
    selected = [r for r in scoped if r.period==period or not r.period or not period]
    if not selected:
        st.info(t("No records match these filters."))
        return
    known_currencies = {r.currency for r in scoped if complete(r) and r.period==period}
    if not currency and len(known_currencies)>1:
        st.warning(t("Choose one currency before comparing values."))
        active = []
    else:
        active = canonical(scoped)
    current = {r.indicator:r for r in active if r.period==period}
    anchor = next(iter(current.values()),None)
    history = [r for r in active if anchor and r.currency==anchor.currency and r.scope==anchor.scope
               and r.period.split("-")[1]==anchor.period.split("-")[1]]
    compare_period = prior_period(period) if period else ""
    previous = {r.indicator:r for r in history if r.period==compare_period}
    ratios = calculations(current,previous)
    growth = {name:value for name,value,_,_ in ratios if name.endswith(" growth")}
    bank = bool(anchor and anchor.sector=="Banking") or any(r.indicator=="Bank operating income" for r in selected)
    headline = "Bank operating income" if bank else "Revenue"
    st.markdown("""
<style>
.fin-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.75rem}
.fin-quality{grid-template-columns:repeat(4,minmax(0,1fr))}
.fin-card{background:#fff;border:1px solid #dae5e1;border-radius:12px;padding:.85rem 1rem;text-align:start}
.fin-quality .fin-card{background:#edf4f1;border-color:#dbe7e2;padding:.65rem .8rem}
.fin-label{font-size:.82rem;color:#34546a;line-height:1.35;overflow-wrap:anywhere}
.fin-number{font-size:clamp(1.2rem,2.7vw,1.75rem);font-weight:700;color:#102a43;margin:.2rem 0}
.fin-source{font-size:.73rem;color:#4e6678;overflow-wrap:anywhere}
.fin-delta{font-size:.75rem;background:#eff3f5;border-radius:5px;padding:.13rem .35rem;display:inline-block}
@media(max-width:660px){
 .fin-grid,.fin-quality{grid-template-columns:repeat(2,minmax(0,1fr));gap:.5rem}
 .fin-card,.fin-quality .fin-card{padding:.7rem}
}
</style>
""",unsafe_allow_html=True)
    def card(label, value, source="", delta=""):
        detail = f'<div class="fin-source" dir="auto">{escape(source)}</div>' if source else ""
        change = f'<bdi class="fin-delta" dir="ltr">{escape(delta)}</bdi>' if delta else ""
        return (f'<div class="fin-card"><div class="fin-label">{escape(t(label))}</div>'
                f'<div class="fin-number"><bdi dir="ltr">{escape(str(value))}</bdi></div>{detail}{change}</div>')
    quality_labels = ["Extracted records","Checked records","Conflicting records","Missing indicators"]
    quality_values = [
        len(selected),sum(r.status in {"Passed consistency checks","Verified against source"} for r in selected),
        sum(r.status=="Conflicting" for r in selected),
        len((set(LABELS)-({"Revenue"} if bank else {"Bank operating income"}))-current.keys()),
    ]
    st.markdown('<div class="fin-grid fin-quality">' + "".join(card(label,value)
                for label,value in zip(quality_labels,quality_values)) + "</div>",unsafe_allow_html=True)
    st.caption(t("Proposed figures require source review. Consistency checks are not source verification."))
    cards=[]
    for name in [headline,*KPI]:
        row=current.get(name)
        source=f"{row.currency} · {t(row.unit)} · {reference(row,t)}" if row else ""
        delta=f"{growth[name+' growth']:+.1f}%" if name+" growth" in growth else ""
        cards.append(card(name,compact(row) if row else "—",source,delta))
    st.markdown('<div class="fin-grid">' + "".join(cards) + "</div>",unsafe_allow_html=True)
    if anchor:
        st.markdown(f'**{t("Executive summary")}**')
        for name in (headline,"Net profit","Operating cash flow"):
            if name in current:
                r=current[name]
                st.markdown(f'<div><bdi dir="ltr">{escape(r.period)}</bdi> · {escape(t(name))}: '
                            f'<bdi dir="ltr">{escape(compact(r))} {escape(r.currency)}</bdi> · '
                            f'{escape(t(r.unit))} · {escape(reference(r,t))} · {escape(t(r.status))}</div>',
                            unsafe_allow_html=True)
        st.caption(t("Reported values and calculated changes are descriptive."))
    main, position, cash, ratio_tab, table_tab, peer = st.tabs([t(x) for x in
        ("Performance", "Financial position", "Cash flow", "Ratios", "Data and evidence", "Company comparison")])
    def series(keys,records):
        return [{"period":r.period,"series":t(r.indicator),"amount":float(Decimal(r.value)),
                 "reference":f"{reference(r,t)} · {r.currency} · {t(r.status)}"}
                for r in sorted(records,key=lambda r:r.period) if r.indicator in keys]
    with main:
        points=series({headline,"Net profit"},history)
        chart(points,"Income and profit by period",t,f"{page}-trend","period","amount","series","line")
        comparison=series({headline,"Net profit"},[*previous.values(),*current.values()])
        if previous:
            chart(comparison,"Year-over-year performance",t,f"{page}-yoy","period","amount","series")
        if not points:
            st.info(t("No compatible financial figures for this view."))
    with position:
        check = position_check(current)
        if check is not None:
            residual,tolerance,_ = check
            detail = t("Assets minus liabilities and equity: {residual:,} {currency}. Rounding tolerance: {tolerance:,}.",
                       residual=residual,currency=anchor.currency,tolerance=tolerance)
            if abs(residual) > tolerance:
                st.warning(t("The reported balance sheet does not reconcile.") + " " + detail)
            else:
                st.caption(detail)
        points=series(set(KPI[1:4]),history)
        chart(points,"Assets, liabilities and equity",t,f"{page}-position","period","amount","series")
        composition=series({"Total liabilities","Total equity"},current.values())
        if len(composition)==2 and all(r["amount"]>=0 for r in composition):
            fig=px.pie(pd.DataFrame(composition),names="series",values="amount",hole=.6,hover_name="reference",
                       color_discrete_sequence=["#44678A","#087F68"])
            fig.update_layout(height=260,margin=dict(l=15,r=15,t=12,b=12))
            st.markdown(f'**{t("Funding composition")}**')
            st.plotly_chart(fig,key=f"{page}-composition")
        if not points:
            st.info(t("No compatible financial figures for this view."))
    with cash:
        points=series({"Operating cash flow","Investing cash flow","Financing cash flow"},history)
        chart(points,"Cash flow by activity",t,f"{page}-cash","period","amount","series")
        if not points:
            st.info(t("No compatible financial figures for this view."))
    with ratio_tab:
        chart([{"period":period,"series":t(name),"ratio":float(value),
                "reference":" | ".join(dict.fromkeys(reference(r,t) for r in inputs))} for name,value,_,inputs in ratios
               if name in RATIO_INPUTS], "Profitability and leverage",t,f"{page}-ratios","period","ratio","series")
        if not ratios:
            st.info(t("Compatible inputs are required to calculate ratios."))
        for name,value,formula,inputs in ratios:
            with st.expander(f"{t(name)} · {value:.2f}%"):
                st.code(formula)
                for letter,r in zip("ABC",inputs):
                    st.write(f'{letter} · {r.period} · {t(r.indicator)} · {amount(r,t)} · {reference(r,t)}')
    with table_tab:
        data=[]
        for r in sorted(selected,key=lambda r:(r.indicator,r.period,r.page)):
            prev=previous.get(r.indicator) if complete(r) and r.period==period else None
            change=None
            if prev and current.get(r.indicator)==r and Decimal(prev.value)>0 :
                change=100*(Decimal(r.value)-Decimal(prev.value))/Decimal(prev.value)
            data.append({t("Indicator"):t(r.indicator),t("Current value"):amount(r,t),
                         t("Previous value"):amount(prev,t),t("Percentage change"):f"{change:.2f}%" if change is not None else "—",
                         t("Validation status"):t(r.status) + (f' · {t("Manually corrected")}' if r.correction else ""),t("Reporting period"):r.period or "—",
                         t("Source reference"):reference(r,t)})
        frame=pd.DataFrame(data)
        st.dataframe(frame,hide_index=True,width="stretch")
        export=pd.DataFrame([{
            **row,t("Company"):r.company,t("Currency"):r.currency,t("Measurement unit"):t(r.unit),
            t("Normalized value"):r.value,t("Original value"):r.original,t("Original indicator"):r.label,
            t("Statement type"):t(r.statement),t("Consolidation scope"):t(r.scope),
            t("Reporting column"):t(r.column),t("Extraction method"):t(r.method),
            t("Source evidence"):r.evidence,t("Official source URL"):r.url,t("Correction note"):r.correction,
        } for row,r in zip(data,sorted(selected,key=lambda r:(r.indicator,r.period,r.page)))])
        st.download_button(t("Export financial CSV"),csv_bytes(export,{}),file_name="financial-records.csv",
                           mime="text/csv",key=f"{page}-export-{state.dataset}-{company}-{period}-{document}-{statement}-{currency}-{scope}",
                           on_click="ignore")
        evidence_panel(selected,t,state,demo or official)
    with peer:
        if anchor:
            compare(canonical(all_records),anchor,t)
        else:
            st.info(t("No compatible financial figures for this view."))
