.PHONY: api bot test

api:
	PYTHONPATH=backend uvicorn app.main:app --reload --port 8000

bot:
	PYTHONPATH=backend python -m bot.main

test:
	PYTHONPATH=backend python -m unittest discover -s tests -v
