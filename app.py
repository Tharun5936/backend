import os
from flask import Flask, request, jsonify, send_from_directory, session
from flask_cors import CORS
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

from config import Config
from models import db, User, WalkIn, Notification, RewardTx

app = Flask(__name__)
app.config.from_object(Config)

# Enable CORS (allow credentials for session cookies if needed, or simple CORS)
CORS(app, supports_credentials=True, resources={r"/api/*": {"origins": "*"}})

# Initialize Database
db.init_app(app)

# Helper function to check allowed file extensions
def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

# Initialize Database tables and create upload folder
with app.app_context():
    db.create_all()
    # Dynamically check for new columns in users table and add if missing
    try:
        engine = db.engine
        with engine.begin() as conn:
            result = conn.execute(db.text("PRAGMA table_info(users)")).fetchall()
            columns = [row[1] for row in result]
            if 'job_search_status' not in columns:
                conn.execute(db.text("ALTER TABLE users ADD COLUMN job_search_status VARCHAR(50) DEFAULT 'Actively Looking'"))
            if 'job_type' not in columns:
                conn.execute(db.text("ALTER TABLE users ADD COLUMN job_type VARCHAR(50) DEFAULT 'Full-time'"))
            if 'desired_location' not in columns:
                conn.execute(db.text("ALTER TABLE users ADD COLUMN desired_location VARCHAR(100)"))
            if 'expected_salary' not in columns:
                conn.execute(db.text("ALTER TABLE users ADD COLUMN expected_salary VARCHAR(50)"))
            if 'notice_period' not in columns:
                conn.execute(db.text("ALTER TABLE users ADD COLUMN notice_period VARCHAR(50) DEFAULT 'Immediate'"))
    except Exception as e:
        print("Error checking or adding columns:", e)

    # Create upload directory if not exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# --- AUTH ENDPOINTS ---

@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.get_json() or {}
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    role = data.get('role', 'jobseeker')

    if not username or not email or not password:
        return jsonify({'error': 'Missing required fields'}), 400

    if User.query.filter_by(username=username).first():
        return jsonify({'error': 'Username already exists'}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'Email already registered'}), 400

    hashed_pw = generate_password_hash(password)
    new_user = User(
        username=username,
        email=email,
        password_hash=hashed_pw,
        role=role,
        reward_points=50 # 50 welcome points
    )
    
    db.session.add(new_user)
    db.session.commit()

    # Create welcome transaction and notification
    welcome_tx = RewardTx(
        user_id=new_user.id,
        points=50,
        description="Welcome Bonus",
        tx_type="earned"
    )
    welcome_noti = Notification(
        user_id=new_user.id,
        message="Welcome to ApexJob! 50 reward points have been added to your profile."
    )
    db.session.add(welcome_tx)
    db.session.add(welcome_noti)
    db.session.commit()

    return jsonify({
        'message': 'User registered successfully',
        'user': new_user.to_dict()
    }), 201

@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    email = data.get('email')
    password = data.get('password')

    if not email or not password:
        return jsonify({'error': 'Missing email or password'}), 400

    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({'error': 'Invalid credentials'}), 401

    session['user_id'] = user.id
    return jsonify({
        'message': 'Logged in successfully',
        'user': user.to_dict()
    }), 200

@app.route('/api/auth/logout', methods=['POST'])
def logout():
    session.pop('user_id', None)
    return jsonify({'message': 'Logged out successfully'}), 200

@app.route('/api/auth/profile/<int:user_id>', methods=['GET'])
def get_profile(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    return jsonify(user.to_dict()), 200

@app.route('/api/auth/profile/update/<int:user_id>', methods=['PUT'])
def update_profile(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    data = request.get_json() or {}
    
    # Check if this is the first time the user completes their profile details to award points
    is_first_profile_completion = False
    if not user.full_name and data.get('full_name'):
        is_first_profile_completion = True

    # Update profile fields
    user.full_name = data.get('full_name', user.full_name)
    user.bio = data.get('bio', user.bio)
    user.contact_number = data.get('contact_number', user.contact_number)
    user.skills = data.get('skills', user.skills)
    user.experience_years = data.get('experience_years', user.experience_years)
    user.desired_job_title = data.get('desired_job_title', user.desired_job_title)
    user.github_link = data.get('github_link', user.github_link)
    user.linkedin_link = data.get('linkedin_link', user.linkedin_link)
    user.job_search_status = data.get('job_search_status', user.job_search_status)
    user.job_type = data.get('job_type', user.job_type)
    user.desired_location = data.get('desired_location', user.desired_location)
    user.expected_salary = data.get('expected_salary', user.expected_salary)
    user.notice_period = data.get('notice_period', user.notice_period)

    # Award points if first profile completion
    if is_first_profile_completion:
        reward_points = 40
        user.reward_points += reward_points
        
        tx = RewardTx(
            user_id=user.id,
            points=reward_points,
            description="Completed Profile Setup",
            tx_type="earned"
        )
        db.session.add(tx)
        
        noti = Notification(
            user_id=user.id,
            message=f"You earned {reward_points} reward points for completing your professional profile!"
        )
        db.session.add(noti)

    db.session.commit()

    return jsonify({
        'message': 'Profile updated successfully!',
        'user': user.to_dict(),
        'first_completion_bonus': is_first_profile_completion
    }), 200


# --- WALK-IN INTERVIEWS ENDPOINTS ---

@app.route('/api/walkins', methods=['GET'])
def get_walkins():
    walkins = WalkIn.query.order_by(WalkIn.created_at.desc()).all()
    return jsonify([w.to_dict() for w in walkins]), 200

@app.route('/api/walkins', methods=['POST'])
def create_walkin():
    title = request.form.get('title')
    company = request.form.get('company')
    description = request.form.get('description')
    date_time = request.form.get('date_time')
    venue = request.form.get('venue')
    contact_info = request.form.get('contact_info')
    uploader_id = request.form.get('uploader_id')

    if not all([title, company, description, date_time, venue, contact_info, uploader_id]):
        return jsonify({'error': 'Missing fields in request'}), 400

    uploader = User.query.get(int(uploader_id))
    if not uploader:
        return jsonify({'error': 'Invalid uploader user'}), 404

    image_path = None
    if 'image' in request.files:
        file = request.files['image']
        if file and allowed_file(file.filename):
            filename = f"{datetime.utcnow().timestamp()}_{secure_filename(file.filename)}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            image_path = f"/static/uploads/{filename}"

    new_walkin = WalkIn(
        title=title,
        company=company,
        description=description,
        date_time=date_time,
        venue=venue,
        contact_info=contact_info,
        image_path=image_path,
        uploader_id=uploader.id
    )
    db.session.add(new_walkin)

    # Award points for posting walk-in (+100 points)
    reward_points = 100
    uploader.reward_points += reward_points
    
    tx = RewardTx(
        user_id=uploader.id,
        points=reward_points,
        description=f"Posted a Walk-In for {company}",
        tx_type="earned"
    )
    db.session.add(tx)

    uploader_noti = Notification(
        user_id=uploader.id,
        message=f"You earned {reward_points} points for posting a walk-in interview detail!"
    )
    db.session.add(uploader_noti)

    # Notify all other users about this new walk-in
    other_users = User.query.filter(User.id != uploader.id).all()
    for ou in other_users:
        db.session.add(Notification(
            user_id=ou.id,
            message=f"New Walk-In Posted: {title} at {company}!"
        ))

    db.session.commit()

    return jsonify({
        'message': 'Walk-in posted successfully and reward points awarded!',
        'walkin': new_walkin.to_dict(),
        'updated_reward_points': uploader.reward_points
    }), 201


# --- NOTIFICATIONS ENDPOINTS ---

@app.route('/api/notifications/<int:user_id>', methods=['GET'])
def get_notifications(user_id):
    notifications = Notification.query.filter_by(user_id=user_id).order_by(Notification.created_at.desc()).limit(20).all()
    return jsonify([n.to_dict() for n in notifications]), 200

@app.route('/api/notifications/mark-read/<int:user_id>', methods=['POST'])
def mark_notifications_read(user_id):
    notifications = Notification.query.filter_by(user_id=user_id, read=False).all()
    for n in notifications:
        n.read = True
    db.session.commit()
    return jsonify({'message': 'Notifications marked as read'}), 200


# --- REWARDS ENDPOINTS ---

@app.route('/api/rewards/history/<int:user_id>', methods=['GET'])
def get_rewards_history(user_id):
    txs = RewardTx.query.filter_by(user_id=user_id).order_by(RewardTx.created_at.desc()).all()
    return jsonify([t.to_dict() for t in txs]), 200

@app.route('/api/rewards/claim', methods=['POST'])
def claim_reward():
    data = request.get_json() or {}
    user_id = data.get('user_id')
    points_to_deduct = data.get('points')
    reward_name = data.get('reward_name')

    if not user_id or not points_to_deduct or not reward_name:
        return jsonify({'error': 'Missing fields'}), 400

    user = User.query.get(int(user_id))
    if not user:
        return jsonify({'error': 'User not found'}), 404

    if user.reward_points < points_to_deduct:
        return jsonify({'error': 'Insufficient points'}), 400

    user.reward_points -= points_to_deduct
    
    tx = RewardTx(
        user_id=user.id,
        points=-points_to_deduct,
        description=f"Redeemed: {reward_name}",
        tx_type="redeemed"
    )
    db.session.add(tx)

    noti = Notification(
        user_id=user.id,
        message=f"You successfully redeemed '{reward_name}' for {points_to_deduct} points!"
    )
    db.session.add(noti)
    db.session.commit()

    return jsonify({
        'message': 'Reward claimed successfully!',
        'updated_reward_points': user.reward_points
    }), 200

@app.route('/api/rewards/award-custom', methods=['POST'])
def award_custom_reward():
    data = request.get_json() or {}
    user_id = data.get('user_id')
    points = data.get('points')
    description = data.get('description')

    if not user_id or not points or not description:
        return jsonify({'error': 'Missing fields'}), 400

    user = User.query.get(int(user_id))
    if not user:
        return jsonify({'error': 'User not found'}), 404

    user.reward_points += points
    tx = RewardTx(
        user_id=user.id,
        points=points,
        description=description,
        tx_type="earned"
    )
    db.session.add(tx)

    noti = Notification(
        user_id=user.id,
        message=f"You earned +{points} points for: {description}!"
    )
    db.session.add(noti)
    db.session.commit()

    return jsonify({
        'message': 'Points awarded successfully!',
        'updated_reward_points': user.reward_points
    }), 200


# --- STATIC CHANNELS (ENGLISH, HINDI, TELUGU) AND CODING GUIDES ---

@app.route('/api/learning', methods=['GET'])
def get_learning_data():
    # Curated channels: English, Hindi, Telugu (exactly one per language)
    channels = [
        {
            'id': 1,
            'name': 'freeCodeCamp.org (English)',
            'url': 'https://www.youtube.com/@freecodecamp',
            'category': 'English Learning Channel',
            'desc': 'Interactive full-stack development, Python, HTML/CSS, and computer science bootcamps explained in clear English.',
            'popular_topic': 'Full-Stack, JavaScript, Python for Beginners'
        },
        {
            'id': 2,
            'name': 'CodeWithHarry (Hindi)',
            'url': 'https://www.youtube.com/@CodeWithHarry',
            'category': 'Hindi Learning Channel',
            'desc': 'Complete programming playlists (Python, Java, web development) structured step-by-step in Hindi language.',
            'popular_topic': 'Web Dev, Python Course, DSA Practice'
        },
        {
            'id': 3,
            'name': 'Telugu Computer World (Telugu)',
            'url': 'https://www.youtube.com/@TeluguComputerWorld',
            'category': 'Telugu Learning Channel',
            'desc': 'Core computer systems guidance, software installs, coding lessons, and database sheets described in Telugu.',
            'popular_topic': 'Programming Basics, MS Excel, Computer Systems'
        }
    ]
    
    guidance = [
        {
            'id': 'guide-1',
            'title': 'Cracking the Front-end Interview',
            'content': '1. Master CSS Layouts (Flexbox & Grid)\n2. Understand JavaScript Closures, Event Loops, and Promises\n3. Learn React Lifecycle, State Hook optimizations, and component rendering cycles.',
            'points': 20
        },
        {
            'id': 'guide-2',
            'title': 'Python Backend Best Practices',
            'content': '1. Use ORM (like SQLAlchemy) to prevent SQL Injection\n2. Secure passwords using hashing algorithms (Bcrypt/PBKDF2)\n3. Implement proper REST API response statuses (200, 201, 400, 401, 500).',
            'points': 20
        },
        {
            'id': 'guide-3',
            'title': 'Writing an Standout Resume',
            'content': '1. Focus on impact: Use "Accomplished X, measured by Y, by doing Z"\n2. Add GitHub projects with active deployment links\n3. Tailor keywords in skills to match the job descriptions directly.',
            'points': 20
        }
    ]

    return jsonify({
        'channels': channels,
        'guidance': guidance
    }), 200

# Route to serve uploads
@app.route('/static/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=True)
