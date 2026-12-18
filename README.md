uvicorn app.main:app --reload

docker compose up -d 

celery -A app.core.celery_app beat --loglevel=info

celery -A app.core.celery_app worker --loglevel=info --pool=solo

{
  "email": "anurag@example.com",
  "password": "password123"
}