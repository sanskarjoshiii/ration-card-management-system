from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
import os
import random
import string
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "your_secret_key"

# Database config
db_config = {
    'host': "localhost",
    'user': "root",
    'password': "Sanskar@1100",
    'database': "ration_card"
}
UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
ALLOWED_EXTENSIONS = {'pdf'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def get_db_connection():
    return mysql.connector.connect(**db_config)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def generate_unique_ration_card_number():
    conn = get_db_connection()
    cursor = conn.cursor()
    while True:
        rand_num = ''.join(random.choices(string.digits, k=2))
        rand_letter = random.choice(string.ascii_uppercase)
        rand_digits = ''.join(random.choices(string.digits, k=6))
        card_no = f"MH{rand_num}{rand_letter}{rand_digits}"
        cursor.execute('SELECT card_number FROM Household WHERE card_number=%s', (card_no,))
        if not cursor.fetchone():
            cursor.close()
            conn.close()
            return card_no

# Customer login/search page
@app.route('/', methods=['GET', 'POST'])
def customer_login():
    if request.method == 'POST':
        card_number = request.form['card_number']
        return redirect(url_for('view_details', card_number=card_number))
    return render_template('index.html')

@app.route('/view_details/<card_number>')
def view_details(card_number):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT * FROM Household WHERE card_number=%s', (card_number,))
    household = cursor.fetchone()
    cursor.execute('SELECT * FROM Member WHERE card_number=%s', (card_number,))
    members = cursor.fetchall()
    cursor.close()
    conn.close()
    if not household:
        flash('Invalid Ration Card Number')
        return redirect(url_for('customer_login'))
    return render_template('details.html', household=household, members=members)

# Admin login & dashboard
@app.route('/admin', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT * FROM Admin WHERE username=%s AND password=%s', (username, password))
        admin = cursor.fetchone()
        cursor.close()
        conn.close()
        if admin:
            session['admin_logged_in'] = True
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid credentials')
    return render_template('admin_login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin_login'))

@app.route('/admin/dashboard')
def admin_dashboard():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT * FROM Household')
    households = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('admin_dashboard.html', households=households)

# Register household (admin only)
@app.route('/admin/register_card', methods=['GET', 'POST'])
def admin_register_card():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
    if request.method == 'POST':
        data = request.form.to_dict()
        files = request.files
        # Validate required
        required_fields = ['full_name', 'dob', 'gender', 'mobile_number', 'aadhaar_number', 'residential_address', 'ration_card_type']
        for field in required_fields:
            if not data.get(field):
                flash(f"{field.replace('_',' ').title()} is required.")
                return redirect(request.url)
        # Family members
        family_members = []
        idx=1
        while f'family_member_name_{idx}' in data:
            name = data.get(f'family_member_name_{idx}')
            relation = data.get(f'family_member_relation_{idx}')
            age = data.get(f'family_member_age_{idx}')
            aadhaar = data.get(f'family_member_aadhaar_{idx}', '')
            if not (name and relation and age):
                flash("All family member fields are required.")
                return redirect(request.url)
            family_members.append({'name':name, 'relation':relation, 'age':age,'aadhaar':aadhaar})
            idx+=1
        if not family_members:
            flash("Add at least one family member.")
            return redirect(request.url)
        # PDFs validation
        def validate_pdf(f):
            if f and f.filename != '' and not allowed_file(f.filename):
                flash("Only PDF files allowed.")
                return False
            return True
        for fname in ['proof_of_address', 'aadhaar_address', 'electricity_water_bill', 'rent_agreement', 'head_pancard_voter', 'income_certificate']:
            if not validate_pdf(files.get(fname)):
                return redirect(request.url)
        for f in files.getlist('family_aadhaar'):
            if not validate_pdf(f):
                return redirect(request.url)
        # Save files
        def save_pdf(f, prefix):
            if f and f.filename != '':
                filename = secure_filename(f.filename)
                filename = f"{prefix}_{filename}"
                path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                f.save(path)
                return path
            return None
        proof_path = save_pdf(files.get('proof_of_address'), 'proof')
        aadhaar_addr_path = save_pdf(files.get('aadhaar_address'), 'aadhaar_addr')
        util_bill_path = save_pdf(files.get('electricity_water_bill'), 'util_bill')
        rent_path = save_pdf(files.get('rent_agreement'), 'rent')
        pan_path = save_pdf(files.get('head_pancard_voter'), 'pan')
        income_path = save_pdf(files.get('income_certificate'), 'income')
        # Generate r card no
        card_no=generate_unique_ration_card_number()
        conn = get_db_connection()
        cursor=conn.cursor()
        cursor.execute("""INSERT INTO Household (card_number, full_name, dob, gender, mobile_number, aadhaar_number, residential_address,
                        proof_of_address, aadhaar_address, electricity_water_bill, rent_agreement, head_pancard_voter, income_certificate, card_type)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                        (card_no, data['full_name'], data['dob'], data['gender'], data['mobile_number'], data['aadhaar_number'], data['residential_address'], proof_path, aadhaar_addr_path, util_bill_path, rent_path, pan_path, income_path, data['ration_card_type']))
        # Save family members
        for m in family_members:
            cursor.execute("INSERT INTO Member (card_number, name, age_or_dob, gender, relation_to_head, aadhaar_number) VALUES (%s,%s,%s,%s,%s,%s)",
                          (card_no, m['name'], m['age'], '', m['relation'], m['aadhaar']))
        conn.commit()
        cursor.close()
        conn.close()
        flash(f'Registration complete. Ration Card No.: {card_no}')
        return redirect(url_for('view_details', card_number=card_no))
    return render_template('register.html', edit_mode=False)

# Edit full household data
@app.route('/admin/edit_card/<card_number>', methods=['GET','POST'])
def edit_card(card_number):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
    conn = get_db_connection()
    cursor=conn.cursor(dictionary=True)
    cursor.execute('SELECT * FROM Household WHERE card_number=%s', (card_number,))
    household=cursor.fetchone()
    cursor.execute('SELECT * FROM Member WHERE card_number=%s', (card_number,))
    members=cursor.fetchall()
    if request.method=='POST':
        data = request.form.to_dict()
        files = request.files
        # Validation same as registration
        required_fields=['full_name','dob','gender','mobile_number','aadhaar_number','residential_address','ration_card_type']
        for f in required_fields:
            if not data.get(f):
                flash(f"{f} is required.")
                return redirect(request.url)
        def save_update_pdf(f, prefix, old_path):
            if f and f.filename != '' and not allowed_file(f.filename):
                flash("Only PDF files allowed.")
                return old_path
            if f and f.filename != '':
                filename = secure_filename(f.filename)
                filename = f"{card_number}_{prefix}_{filename}"
                path=os.path.join(app.config['UPLOAD_FOLDER'], filename)
                f.save(path)
                if old_path and os.path.exists(old_path):
                    try: os.remove(old_path)
                    except: pass
                return path
            return old_path
        # Save or keep old files
        updated_files={}
        for fname in ['proof_of_address', 'aadhaar_address', 'electricity_water_bill', 'rent_agreement', 'head_pancard_voter', 'income_certificate']:
            updated_files[fname]=save_update_pdf(files.get(fname), fname, household.get(fname))
        # Update household
        cursor2=conn.cursor()
        cursor2.execute("""UPDATE Household SET full_name=%s, dob=%s, gender=%s, mobile_number=%s, aadhaar_number=%s,
                        residential_address=%s, proof_of_address=%s, aadhaar_address=%s, electricity_water_bill=%s,
                        rent_agreement=%s, head_pancard_voter=%s, income_certificate=%s, card_type=%s WHERE card_number=%s""",
                       (data['full_name'], data['dob'], data['gender'], data['mobile_number'], data['aadhaar_number'], data['residential_address'], updated_files['proof_of_address'], updated_files['aadhaar_address'], updated_files['electricity_water_bill'], updated_files['rent_agreement'], updated_files['head_pancard_voter'], updated_files['income_certificate'], data['ration_card_type'], card_number))
        conn.commit()
        cursor2.close()
        flash("Household data updated.")
        return redirect(url_for('admin_dashboard'))
    cursor.close()
    conn.close()
    return render_template('register.html', edit_mode=True, household=household, members=members)

# Delete household
@app.route('/admin/delete_card/<card_number>', methods=['POST'])
def delete_card(card_number):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
    conn=get_db_connection()
    cursor=conn.cursor()
    cursor.execute('DELETE FROM Member WHERE card_number=%s', (card_number,))
    cursor.execute('DELETE FROM Household WHERE card_number=%s', (card_number,))
    conn.commit()
    cursor.close()
    conn.close()
    flash('Household deleted.')
    return redirect(url_for('admin_dashboard'))

if __name__ == '__main__':
    app.run(debug=True)
