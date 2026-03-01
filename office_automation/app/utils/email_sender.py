import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from app.database import get_db

class Mailer:
    def __init__(self):
        self.db = get_db()
        settings = self.db.execute('SELECT * FROM global_settings').fetchall()
        self.config = {row['setting_key']: row['setting_value'] for row in settings}
        
        self.server = self.config.get('smtp_server')
        self.port = int(self.config.get('smtp_port', 587) or 587)
        self.username = self.config.get('smtp_username')
        self.password = self.config.get('smtp_password')
        self.sender_name = self.config.get('smtp_sender_name', 'Priya Agency')
        self.use_tls = self.config.get('smtp_use_tls', '1') == '1'
        
    def is_configured(self):
        return all([self.server, self.port, self.username, self.password])

    def render_template(self, template_name, context_dict):
        """
        Fetches an email template from DB and injects context variables.
        Returns (subject, body_html)
        """
        template_row = self.db.execute(
            'SELECT subject, body_html FROM email_templates WHERE template_name = ?',
            (template_name,)
        ).fetchone()
        
        if not template_row:
            raise ValueError(f"Email Template '{template_name}' not found.")
            
        subject = template_row['subject']
        body = template_row['body_html']
        
        # Always inject sender_name automatically
        if 'sender_name' not in context_dict:
            context_dict['sender_name'] = self.sender_name
            
        # Replace placeholders like {{party_name}}
        for key, value in context_dict.items():
            placeholder = f"{{{{ {key} }}}}"  # {{ key }}
            placeholder_no_space = f"{{{{{key}}}}}" # {{key}}
            
            subject = subject.replace(placeholder, str(value)).replace(placeholder_no_space, str(value))
            body = body.replace(placeholder, str(value)).replace(placeholder_no_space, str(value))
            
        return subject, body

    def send_email(self, to_email, subject, body_html):
        """
        Sends an HTML email.
        """
        if not self.is_configured():
            raise Exception("SMTP is not configured in Settings.")
            
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = f"{self.sender_name} <{self.username}>"
        msg['To'] = to_email

        # Attach HTML body
        part = MIMEText(body_html, 'html')
        msg.attach(part)

        try:
            # Connect to SMTP
            server = smtplib.SMTP(self.server, self.port)
            server.ehlo()
            
            if self.use_tls:
                server.starttls()
                server.ehlo()
                
            server.login(self.username, self.password)
            server.sendmail(self.username, to_email, msg.as_string())
            server.quit()
            return True, "Email sent successfully"
        except Exception as e:
            return False, f"Failed to send email: {str(e)}"
