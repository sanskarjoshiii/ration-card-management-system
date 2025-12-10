CREATE TABLE Admin (
    username VARCHAR(255) PRIMARY KEY,
    password VARCHAR(255) NOT NULL
);

INSERT INTO Admin (username, password) VALUES ('admin', 'admin123');

CREATE TABLE Household (
    card_number VARCHAR(32) PRIMARY KEY,
    full_name VARCHAR(255) NOT NULL,                    -- Head of Family full name
    dob DATE NOT NULL,                                  -- Date of Birth
    gender VARCHAR(10) NOT NULL,
    mobile_number VARCHAR(15) NOT NULL,
    aadhaar_number VARCHAR(12) NOT NULL,
    residential_address TEXT NOT NULL,
    proof_of_address VARCHAR(255),                      -- File path to PDF (optional)
    aadhaar_address VARCHAR(255),
    electricity_water_bill VARCHAR(255),
    rent_agreement VARCHAR(255),
    head_pancard_voter VARCHAR(255),
    income_certificate VARCHAR(255),
    card_type VARCHAR(10) NOT NULL,                      -- PHH, AAY, APL
    registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE Member (
    member_id INT AUTO_INCREMENT PRIMARY KEY,
    card_number VARCHAR(32),
    name VARCHAR(255) NOT NULL,
    age_or_dob VARCHAR(20) NOT NULL,                    -- Can hold age or DOB
    gender VARCHAR(10),
    relation_to_head VARCHAR(255) NOT NULL,
    aadhaar_number VARCHAR(12),
    FOREIGN KEY (card_number) REFERENCES Household(card_number) ON DELETE CASCADE
);

CREATE TABLE FamilyMemberAadhaarDocs (
    doc_id INT AUTO_INCREMENT PRIMARY KEY,
    card_number VARCHAR(32),
    file_path VARCHAR(255) NOT NULL,
    FOREIGN KEY (card_number) REFERENCES Household(card_number) ON DELETE CASCADE
);
