from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='jobseeker')  # 'jobseeker' or 'recruiter'
    reward_points = db.Column(db.Integer, default=50)     # Default signup points
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # New Profile & Job Portal Info Fields
    full_name = db.Column(db.String(100), nullable=True)
    bio = db.Column(db.Text, nullable=True)
    contact_number = db.Column(db.String(20), nullable=True)
    skills = db.Column(db.String(250), nullable=True)
    experience_years = db.Column(db.Integer, nullable=True)
    desired_job_title = db.Column(db.String(100), nullable=True)
    github_link = db.Column(db.String(150), nullable=True)
    linkedin_link = db.Column(db.String(150), nullable=True)
    job_search_status = db.Column(db.String(50), nullable=True, default='Actively Looking')
    job_type = db.Column(db.String(50), nullable=True, default='Full-time')
    desired_location = db.Column(db.String(100), nullable=True)
    expected_salary = db.Column(db.String(50), nullable=True)
    notice_period = db.Column(db.String(50), nullable=True, default='Immediate')
    
    # Relationships
    walkins = db.relationship('WalkIn', backref='uploader', lazy=True)
    notifications = db.relationship('Notification', backref='user', lazy=True)
    reward_txs = db.relationship('RewardTx', backref='user', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'role': self.role,
            'reward_points': self.reward_points,
            'created_at': self.created_at.isoformat(),
            # Profile fields
            'full_name': self.full_name or '',
            'bio': self.bio or '',
            'contact_number': self.contact_number or '',
            'skills': self.skills or '',
            'experience_years': self.experience_years or 0,
            'desired_job_title': self.desired_job_title or '',
            'github_link': self.github_link or '',
            'linkedin_link': self.linkedin_link or '',
            'job_search_status': self.job_search_status or 'Actively Looking',
            'job_type': self.job_type or 'Full-time',
            'desired_location': self.desired_location or '',
            'expected_salary': self.expected_salary or '',
            'notice_period': self.notice_period or 'Immediate'
        }

class WalkIn(db.Model):
    __tablename__ = 'walkins'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    company = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    date_time = db.Column(db.String(100), nullable=False)
    venue = db.Column(db.String(250), nullable=False)
    contact_info = db.Column(db.String(150), nullable=False)
    image_path = db.Column(db.String(250), nullable=True)
    uploader_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'company': self.company,
            'description': self.description,
            'date_time': self.date_time,
            'venue': self.venue,
            'contact_info': self.contact_info,
            'image_path': self.image_path,
            'uploader_name': self.uploader.username if self.uploader else 'Anonymous',
            'created_at': self.created_at.isoformat()
        }

class Notification(db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    message = db.Column(db.String(250), nullable=False)
    read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'message': self.message,
            'read': self.read,
            'created_at': self.created_at.isoformat()
        }

class RewardTx(db.Model):
    __tablename__ = 'reward_transactions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    points = db.Column(db.Integer, nullable=False)
    description = db.Column(db.String(250), nullable=False)
    tx_type = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'points': self.points,
            'description': self.description,
            'tx_type': self.tx_type,
            'created_at': self.created_at.isoformat()
        }
