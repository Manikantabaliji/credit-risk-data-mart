.PHONY: setup all dashboard docs clean

setup:
	python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt

all:
	python run_pipeline.py

dashboard:
	streamlit run dashboard/app.py

docs:
	cd dbt && dbt docs generate --profiles-dir . && dbt docs serve --profiles-dir .

clean:
	rm -f data/credit_risk.duckdb && rm -rf data/raw dbt/target dbt/logs
