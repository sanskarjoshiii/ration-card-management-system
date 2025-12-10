from flask import Flask, render_template, request, redirect, url_for, flash, session
import mysql.connector
import os
import random
import string
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "your_secret_key"

# ---------------- DATABASE CONFIG ----------------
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
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size


# ---------------- HELPER FUNCTIONS ----------------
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


# ---------------- CUSTOMER ROUTES ----------------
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


# ---------------- ADMIN ROUTES ----------------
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


# ---------------- REGISTER HOUSEHOLD ----------------
@app.route('/admin/register_card', methods=['GET', 'POST'])
def admin_register_card():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    if request.method == 'POST':
        try:
            data = request.form.to_dict()
            files = request.files

            # Validate required fields
            required_fields = ['full_name', 'dob', 'gender', 'mobile_number', 'aadhaar_number',
                               'residential_address', 'ration_card_type']
            for field in required_fields:
                if not data.get(field):
                    flash(f"{field.replace('_', ' ').title()} is required.")
                    return render_template('register.html', edit_mode=False, form_data=data)

            # Collect family members
            family_members = []
            idx = 1
            while f'family_member_name_{idx}' in data:
                name = data.get(f'family_member_name_{idx}', '').strip()
                relation = data.get(f'family_member_relation_{idx}', '').strip()
                dob = data.get(f'family_member_dob_{idx}', '').strip()
                aadhaar = data.get(f'family_member_aadhaar_{idx}', '').strip()

                if name and relation and dob:
                    family_members.append({
                        'name': name, 
                        'relation': relation, 
                        'dob': dob, 
                        'aadhaar': aadhaar
                    })
                idx += 1

            if not family_members:
                flash("Please add at least one family member.")
                return render_template('register.html', edit_mode=False, form_data=data)

            # PDF validation helper
            def validate_and_save_pdf(file_key, prefix):
                f = files.get(file_key)
                if f and f.filename != '':
                    if not allowed_file(f.filename):
                        flash(f"Only PDF files are allowed for {file_key.replace('_', ' ')}.")
                        return None, False
                    filename = secure_filename(f.filename)
                    filename = f"{prefix}_{filename}"
                    path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                    f.save(path)
                    return path, True
                return None, True

            # Save all PDF files
            proof_path, valid = validate_and_save_pdf('proof_of_address', 'proof')
            if not valid:
                return render_template('register.html', edit_mode=False, form_data=data)
            
            aadhaar_addr_path, valid = validate_and_save_pdf('aadhaar_address', 'aadhaar_addr')
            if not valid:
                return render_template('register.html', edit_mode=False, form_data=data)
            
            util_bill_path, valid = validate_and_save_pdf('electricity_water_bill', 'util_bill')
            if not valid:
                return render_template('register.html', edit_mode=False, form_data=data)
            
            rent_path, valid = validate_and_save_pdf('rent_agreement', 'rent')
            if not valid:
                return render_template('register.html', edit_mode=False, form_data=data)
            
            pan_path, valid = validate_and_save_pdf('head_pancard_voter', 'pan')
            if not valid:
                return render_template('register.html', edit_mode=False, form_data=data)
            
            income_path, valid = validate_and_save_pdf('income_certificate', 'income')
            if not valid:
                return render_template('register.html', edit_mode=False, form_data=data)

            # Generate Ration Card Number
            card_no = generate_unique_ration_card_number()

            # Insert into Database
            conn = get_db_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO Household (card_number, full_name, dob, gender, mobile_number, aadhaar_number,
                                       residential_address, proof_of_address, aadhaar_address, electricity_water_bill,
                                       rent_agreement, head_pancard_voter, income_certificate, card_type)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (card_no, data['full_name'], data['dob'], data['gender'], data['mobile_number'],
                  data['aadhaar_number'], data['residential_address'], proof_path, aadhaar_addr_path,
                  util_bill_path, rent_path, pan_path, income_path, data['ration_card_type']))

            # Save family members
            for m in family_members:
                cursor.execute("""
                    INSERT INTO Member (card_number, name, age_or_dob, gender, relation_to_head, aadhaar_number)
                    VALUES (%s,%s,%s,%s,%s,%s)
                """, (card_no, m['name'], m['dob'], '', m['relation'], m['aadhaar']))

            conn.commit()
            cursor.close()
            conn.close()

            flash(f'Registration successful! Ration Card Number: {card_no}')
            return redirect(url_for('view_details', card_number=card_no))

        except Exception as e:
            flash(f'Error during registration: {str(e)}')
            print(f"Registration error: {str(e)}")  # For debugging
            return render_template('register.html', edit_mode=False, form_data=request.form.to_dict())

    return render_template('register.html', edit_mode=False)


# ---------------- EDIT HOUSEHOLD ----------------
@app.route('/admin/edit_card/<card_number>', methods=['GET', 'POST'])
def edit_card(card_number):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT * FROM Household WHERE card_number=%s', (card_number,))
    household = cursor.fetchone()
    cursor.execute('SELECT * FROM Member WHERE card_number=%s', (card_number,))
    members = cursor.fetchall()

    if not household:
        flash("Household not found.")
        cursor.close()
        conn.close()
        return redirect(url_for('admin_dashboard'))

    if request.method == 'POST':
        try:
            data = request.form.to_dict()
            files = request.files

            # Validate required fields
            required_fields = ['full_name', 'dob', 'gender', 'mobile_number', 'aadhaar_number',
                               'residential_address', 'ration_card_type']
            for f in required_fields:
                if not data.get(f):
                    flash(f"{f.replace('_', ' ').title()} is required.")
                    cursor.close()
                    conn.close()
                    return redirect(request.url)

            # Helper to save/update PDFs
            def save_update_pdf(file_key, prefix, old_path):
                f = files.get(file_key)
                if f and f.filename != '':
                    if not allowed_file(f.filename):
                        flash(f"Only PDF files are allowed for {file_key.replace('_', ' ')}.")
                        return old_path, False
                    filename = secure_filename(f.filename)
                    filename = f"{card_number}_{prefix}_{filename}"
                    path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                    f.save(path)
                    # Remove old file
                    if old_path and os.path.exists(old_path):
                        try:
                            os.remove(old_path)
                        except:
                            pass
                    return path, True
                return old_path, True

            # Update all file paths
            updated_files = {}
            file_fields = ['proof_of_address', 'aadhaar_address', 'electricity_water_bill',
                          'rent_agreement', 'head_pancard_voter', 'income_certificate']
            
            for fname in file_fields:
                updated_files[fname], valid = save_update_pdf(fname, fname, household.get(fname))
                if not valid:
                    cursor.close()
                    conn.close()
                    return redirect(request.url)

            # Update household in database
            cursor2 = conn.cursor()
            cursor2.execute("""
                UPDATE Household SET full_name=%s, dob=%s, gender=%s, mobile_number=%s, aadhaar_number=%s,
                residential_address=%s, proof_of_address=%s, aadhaar_address=%s, electricity_water_bill=%s,
                rent_agreement=%s, head_pancard_voter=%s, income_certificate=%s, card_type=%s WHERE card_number=%s
            """, (data['full_name'], data['dob'], data['gender'], data['mobile_number'],
                  data['aadhaar_number'], data['residential_address'], updated_files['proof_of_address'],
                  updated_files['aadhaar_address'], updated_files['electricity_water_bill'],
                  updated_files['rent_agreement'], updated_files['head_pancard_voter'],
                  updated_files['income_certificate'], data['ration_card_type'], card_number))

            # Update family members
            cursor2.execute('DELETE FROM Member WHERE card_number=%s', (card_number,))
            
            idx = 1
            while f'family_member_name_{idx}' in data:
                name = data.get(f'family_member_name_{idx}', '').strip()
                relation = data.get(f'family_member_relation_{idx}', '').strip()
                dob = data.get(f'family_member_dob_{idx}', '').strip()
                aadhaar = data.get(f'family_member_aadhaar_{idx}', '').strip()

                if name and relation and dob:
                    cursor2.execute("""
                        INSERT INTO Member (card_number, name, age_or_dob, gender, relation_to_head, aadhaar_number)
                        VALUES (%s,%s,%s,%s,%s,%s)
                    """, (card_number, name, dob, '', relation, aadhaar))
                idx += 1

            conn.commit()
            cursor2.close()
            cursor.close()
            conn.close()
            
            flash("Household updated successfully!")
            return redirect(url_for('admin_dashboard'))

        except Exception as e:
            flash(f"Error updating household: {str(e)}")
            print(f"Update error: {str(e)}")  # For debugging
            cursor.close()
            conn.close()
            return redirect(request.url)

    cursor.close()
    conn.close()
    return render_template('register.html', edit_mode=True, household=household, members=members)


# ---------------- DELETE HOUSEHOLD ----------------
@app.route('/admin/delete_card/<card_number>', methods=['POST'])
def delete_card(card_number):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM Member WHERE card_number=%s', (card_number,))
        cursor.execute('DELETE FROM Household WHERE card_number=%s', (card_number,))
        conn.commit()
        cursor.close()
        conn.close()

        flash('Household deleted successfully.')
    except Exception as e:
        flash(f'Error deleting household: {str(e)}')
    
    return redirect(url_for('admin_dashboard'))


# ---------------- MAIN ----------------
if __name__ == '__main__':
    app.run(debug=True)