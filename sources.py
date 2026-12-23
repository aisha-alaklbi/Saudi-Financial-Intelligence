DEMO = [dict(company=c, source='Synthetic demonstration', page=1, text=t) for c,t in [
('Demo Energy','Revenue increased due to higher sales volumes. Net profit improved compared with the prior year.'),
('Demo Energy','Operating costs increased and management identified commodity price volatility as a key risk.'),
('Demo Bank','Net income rose as financing demand increased and credit losses declined.'),
('Demo Bank','The board scheduled its next ordinary meeting. No financial guidance was issued.'),
('Demo Telecom','Revenue declined as competition intensified. Management noted pressure on margins.'),
('Demo Telecom','The company expanded its network and reported improved customer retention.')]]

# Publisher report libraries. PDFs are imported by the user from the publisher.
PUBLISHERS = {
    "Saudi Aramco · Energy": "https://www.aramco.com/en/investors/annual-reports",
    "Saudi National Bank · Banking": "https://www.alahli.com/en/pages/about-us/investor-relations",
    "stc · Telecommunications": "https://www.stc.com.sa/content/stcgroupwebsite/sa/en/investors.html",
    "Saudi Exchange · Listed companies": "https://www.saudiexchange.sa/",
}
