import os
import smtplib
from email.message import EmailMessage

from dotenv import load_dotenv

load_dotenv()

def send_gmail(to_email: str, subject: str, body: str) -> None:
    sender = os.environ["GMAIL_USER"]
    app_password = os.environ["GMAIL_APP_PASSWORD"]

    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(sender, app_password)
        smtp.send_message(msg)

    print(f"[Email Service] Successfully sent email to {to_email}")
