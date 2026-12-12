import json
from sqlalchemy.orm import Session
from app.database import models


DEPARTMENTS_DATA = [
    {"code": "CSE", "name": "Computer Science & Engineering", "head_email": "hod.cse@nexus.edu.in"},
    {"code": "ECE", "name": "Electronics & Communication Engineering", "head_email": "hod.ece@nexus.edu.in"},
    {"code": "EEE", "name": "Electrical & Electronics Engineering", "head_email": "hod.eee@nexus.edu.in"},
    {"code": "MECH", "name": "Mechanical Engineering", "head_email": "hod.mech@nexus.edu.in"},
    {"code": "CIVIL", "name": "Civil Engineering", "head_email": "hod.civil@nexus.edu.in"},
    {"code": "CHEM", "name": "Chemical Engineering", "head_email": "hod.chem@nexus.edu.in"},
]

BATCHES_DATA = [
    # 4 Divisions of CSE
    {"code": "CSE-A", "name": "CSE Sem-5 Division A", "dept": "CSE", "semester": 5, "student_count": 62},
    {"code": "CSE-B", "name": "CSE Sem-5 Division B", "dept": "CSE", "semester": 5, "student_count": 60},
    {"code": "CSE-C", "name": "CSE Sem-5 Division C", "dept": "CSE", "semester": 5, "student_count": 58},
    {"code": "CSE-D", "name": "CSE Sem-5 Division D", "dept": "CSE", "semester": 5, "student_count": 64},
    # 3 Divisions of ECE
    {"code": "ECE-A", "name": "ECE Sem-5 Division A", "dept": "ECE", "semester": 5, "student_count": 60},
    {"code": "ECE-B", "name": "ECE Sem-5 Division B", "dept": "ECE", "semester": 5, "student_count": 58},
    {"code": "ECE-C", "name": "ECE Sem-5 Division C", "dept": "ECE", "semester": 5, "student_count": 56},
    # 3 Divisions of EEE
    {"code": "EEE-A", "name": "EEE Sem-5 Division A", "dept": "EEE", "semester": 5, "student_count": 55},
    {"code": "EEE-B", "name": "EEE Sem-5 Division B", "dept": "EEE", "semester": 5, "student_count": 54},
    {"code": "EEE-C", "name": "EEE Sem-5 Division C", "dept": "EEE", "semester": 5, "student_count": 52},
    # 2 Divisions of MECH
    {"code": "MECH-A", "name": "MECH Sem-5 Division A", "dept": "MECH", "semester": 5, "student_count": 60},
    {"code": "MECH-B", "name": "MECH Sem-5 Division B", "dept": "MECH", "semester": 5, "student_count": 58},
    # 2 Divisions of CIVIL
    {"code": "CIVIL-A", "name": "CIVIL Sem-5 Division A", "dept": "CIVIL", "semester": 5, "student_count": 54},
    {"code": "CIVIL-B", "name": "CIVIL Sem-5 Division B", "dept": "CIVIL", "semester": 5, "student_count": 52},
    # 2 Divisions of CHEM
    {"code": "CHEM-A", "name": "CHEM Sem-5 Division A", "dept": "CHEM", "semester": 5, "student_count": 48},
    {"code": "CHEM-B", "name": "CHEM Sem-5 Division B", "dept": "CHEM", "semester": 5, "student_count": 46},
]

FACULTY_DATA = [
    # CSE (8)
    {"employee_id": "FAC-CSE-01", "name": "Dr. Arjun Deshmukh", "email": "arjun.deshmukh@nexus.edu.in", "dept": "CSE", "designation": "Professor", "max_weekly_hours": 18, "blocked": [(0, 0), (4, 6)]},
    {"employee_id": "FAC-CSE-02", "name": "Prof. Sneha Kulkarni", "email": "sneha.kulkarni@nexus.edu.in", "dept": "CSE", "designation": "Associate Professor", "max_weekly_hours": 18, "blocked": [(2, 6)]},
    {"employee_id": "FAC-CSE-03", "name": "Dr. Vikramaditya Rao", "email": "vikram.rao@nexus.edu.in", "dept": "CSE", "designation": "Professor", "max_weekly_hours": 18, "blocked": [(1, 0)]},
    {"employee_id": "FAC-CSE-04", "name": "Prof. Meera Iyer", "email": "meera.iyer@nexus.edu.in", "dept": "CSE", "designation": "Assistant Professor", "max_weekly_hours": 18, "blocked": [(3, 6)]},
    {"employee_id": "FAC-CSE-05", "name": "Prof. Rohan Patil", "email": "rohan.patil@nexus.edu.in", "dept": "CSE", "designation": "Assistant Professor", "max_weekly_hours": 18, "blocked": []},
    {"employee_id": "FAC-CSE-06", "name": "Dr. Ananya Nair", "email": "ananya.nair@nexus.edu.in", "dept": "CSE", "designation": "Associate Professor", "max_weekly_hours": 18, "blocked": [(4, 5)]},
    {"employee_id": "FAC-CSE-07", "name": "Prof. Karthik Hegde", "email": "karthik.hegde@nexus.edu.in", "dept": "CSE", "designation": "Assistant Professor", "max_weekly_hours": 18, "blocked": []},
    {"employee_id": "FAC-CSE-08", "name": "Prof. Divya Menon", "email": "divya.menon@nexus.edu.in", "dept": "CSE", "designation": "Assistant Professor", "max_weekly_hours": 18, "blocked": [(0, 6)]},
    # ECE (6)
    {"employee_id": "FAC-ECE-01", "name": "Dr. Siddharth Joshi", "email": "siddharth.joshi@nexus.edu.in", "dept": "ECE", "designation": "Professor", "max_weekly_hours": 18, "blocked": [(0, 0)]},
    {"employee_id": "FAC-ECE-02", "name": "Prof. Kavita Sharma", "email": "kavita.sharma@nexus.edu.in", "dept": "ECE", "designation": "Associate Professor", "max_weekly_hours": 18, "blocked": []},
    {"employee_id": "FAC-ECE-03", "name": "Dr. Nikhil Bhat", "email": "nikhil.bhat@nexus.edu.in", "dept": "ECE", "designation": "Associate Professor", "max_weekly_hours": 18, "blocked": [(4, 6)]},
    {"employee_id": "FAC-ECE-04", "name": "Prof. Priya Krishnan", "email": "priya.krishnan@nexus.edu.in", "dept": "ECE", "designation": "Assistant Professor", "max_weekly_hours": 18, "blocked": []},
    {"employee_id": "FAC-ECE-05", "name": "Prof. Aditya Verma", "email": "aditya.verma@nexus.edu.in", "dept": "ECE", "designation": "Assistant Professor", "max_weekly_hours": 18, "blocked": [(2, 0)]},
    {"employee_id": "FAC-ECE-06", "name": "Prof. Nisha Agarwal", "email": "nisha.agarwal@nexus.edu.in", "dept": "ECE", "designation": "Assistant Professor", "max_weekly_hours": 18, "blocked": []},
    # EEE (6)
    {"employee_id": "FAC-EEE-01", "name": "Dr. Rajeshwar Kamat", "email": "rajeshwar.kamat@nexus.edu.in", "dept": "EEE", "designation": "Professor", "max_weekly_hours": 18, "blocked": [(1, 6)]},
    {"employee_id": "FAC-EEE-02", "name": "Prof. Sunita Shetty", "email": "sunita.shetty@nexus.edu.in", "dept": "EEE", "designation": "Associate Professor", "max_weekly_hours": 18, "blocked": []},
    {"employee_id": "FAC-EEE-03", "name": "Dr. Praveen Gowda", "email": "praveen.gowda@nexus.edu.in", "dept": "EEE", "designation": "Associate Professor", "max_weekly_hours": 18, "blocked": [(3, 0)]},
    {"employee_id": "FAC-EEE-04", "name": "Prof. Swati Deshpande", "email": "swati.deshpande@nexus.edu.in", "dept": "EEE", "designation": "Assistant Professor", "max_weekly_hours": 18, "blocked": []},
    {"employee_id": "FAC-EEE-05", "name": "Prof. Harish Murthy", "email": "harish.murthy@nexus.edu.in", "dept": "EEE", "designation": "Assistant Professor", "max_weekly_hours": 18, "blocked": []},
    {"employee_id": "FAC-EEE-06", "name": "Prof. Pooja Kulkarni", "email": "pooja.kulkarni@nexus.edu.in", "dept": "EEE", "designation": "Assistant Professor", "max_weekly_hours": 18, "blocked": [(4, 6)]},
    # MECH (4)
    {"employee_id": "FAC-MECH-01", "name": "Dr. Maheshwar Naik", "email": "maheshwar.naik@nexus.edu.in", "dept": "MECH", "designation": "Professor", "max_weekly_hours": 18, "blocked": [(0, 6)]},
    {"employee_id": "FAC-MECH-02", "name": "Prof. Deepak Chavan", "email": "deepak.chavan@nexus.edu.in", "dept": "MECH", "designation": "Associate Professor", "max_weekly_hours": 18, "blocked": []},
    {"employee_id": "FAC-MECH-03", "name": "Prof. Raghavendra Shenoy", "email": "raghav.shenoy@nexus.edu.in", "dept": "MECH", "designation": "Assistant Professor", "max_weekly_hours": 18, "blocked": [(2, 6)]},
    {"employee_id": "FAC-MECH-04", "name": "Prof. Ashwini Biradar", "email": "ashwini.biradar@nexus.edu.in", "dept": "MECH", "designation": "Assistant Professor", "max_weekly_hours": 18, "blocked": []},
    # CIVIL (4)
    {"employee_id": "FAC-CIVIL-01", "name": "Dr. Suresh Angadi", "email": "suresh.angadi@nexus.edu.in", "dept": "CIVIL", "designation": "Professor", "max_weekly_hours": 18, "blocked": [(1, 0)]},
    {"employee_id": "FAC-CIVIL-02", "name": "Prof. Rekha Sawant", "email": "rekha.sawant@nexus.edu.in", "dept": "CIVIL", "designation": "Associate Professor", "max_weekly_hours": 18, "blocked": []},
    {"employee_id": "FAC-CIVIL-03", "name": "Prof. Kiran Pawar", "email": "kiran.pawar@nexus.edu.in", "dept": "CIVIL", "designation": "Assistant Professor", "max_weekly_hours": 18, "blocked": []},
    {"employee_id": "FAC-CIVIL-04", "name": "Prof. Nandini Joshi", "email": "nandini.joshi@nexus.edu.in", "dept": "CIVIL", "designation": "Assistant Professor", "max_weekly_hours": 18, "blocked": [(4, 6)]},
    # CHEM (4)
    {"employee_id": "FAC-CHEM-01", "name": "Dr. Vivek Subramanian", "email": "vivek.subramanian@nexus.edu.in", "dept": "CHEM", "designation": "Professor", "max_weekly_hours": 18, "blocked": [(0, 0)]},
    {"employee_id": "FAC-CHEM-02", "name": "Prof. Pallavi Gokhale", "email": "pallavi.gokhale@nexus.edu.in", "dept": "CHEM", "designation": "Associate Professor", "max_weekly_hours": 18, "blocked": []},
    {"employee_id": "FAC-CHEM-03", "name": "Prof. Tarun Chatterjee", "email": "tarun.chatterjee@nexus.edu.in", "dept": "CHEM", "designation": "Assistant Professor", "max_weekly_hours": 18, "blocked": []},
    {"employee_id": "FAC-CHEM-04", "name": "Prof. Shreya Banerjee", "email": "shreya.banerjee@nexus.edu.in", "dept": "CHEM", "designation": "Assistant Professor", "max_weekly_hours": 18, "blocked": [(3, 6)]},
]

ROOMS_DATA = [
    # Classrooms (12) — varied capacities so room capacity constraint is actively tested
    {"code": "LH-101", "name": "Lecture Hall 101", "building": "Academic Block A", "room_type": "CLASSROOM", "lab_domain": None, "capacity": 70},
    {"code": "LH-102", "name": "Lecture Hall 102", "building": "Academic Block A", "room_type": "CLASSROOM", "lab_domain": None, "capacity": 70},
    {"code": "LH-103", "name": "Lecture Hall 103", "building": "Academic Block A", "room_type": "CLASSROOM", "lab_domain": None, "capacity": 65},
    {"code": "LH-104", "name": "Lecture Hall 104", "building": "Academic Block A", "room_type": "CLASSROOM", "lab_domain": None, "capacity": 65},
    {"code": "LH-105", "name": "Lecture Hall 105", "building": "Academic Block A", "room_type": "CLASSROOM", "lab_domain": None, "capacity": 60},
    {"code": "LH-106", "name": "Lecture Hall 106 (Compact)", "building": "Academic Block A", "room_type": "CLASSROOM", "lab_domain": None, "capacity": 55},
    {"code": "LH-201", "name": "Lecture Hall 201", "building": "Academic Block B", "room_type": "CLASSROOM", "lab_domain": None, "capacity": 70},
    {"code": "LH-202", "name": "Lecture Hall 202", "building": "Academic Block B", "room_type": "CLASSROOM", "lab_domain": None, "capacity": 65},
    {"code": "LH-203", "name": "Lecture Hall 203", "building": "Academic Block B", "room_type": "CLASSROOM", "lab_domain": None, "capacity": 60},
    {"code": "LH-204", "name": "Lecture Hall 204 (Compact)", "building": "Academic Block B", "room_type": "CLASSROOM", "lab_domain": None, "capacity": 55},
    {"code": "SH-301", "name": "Smart Seminar Hall 301", "building": "Innovation Center", "room_type": "CLASSROOM", "lab_domain": None, "capacity": 120},
    {"code": "SH-302", "name": "Smart Seminar Hall 302", "building": "Innovation Center", "room_type": "CLASSROOM", "lab_domain": None, "capacity": 90},
    # Laboratories (13 across 6 domains, >= 2 per domain so outage swap always has alternatives)
    {"code": "CSE-LAB-1", "name": "Systems & Algorithms Lab 1", "building": "Computing Center", "room_type": "LAB", "lab_domain": "CSE", "capacity": 70},
    {"code": "CSE-LAB-2", "name": "Database & Cloud Lab 2", "building": "Computing Center", "room_type": "LAB", "lab_domain": "CSE", "capacity": 70},
    {"code": "CSE-LAB-3", "name": "AI & Networks Lab 3", "building": "Computing Center", "room_type": "LAB", "lab_domain": "CSE", "capacity": 65},
    {"code": "ECE-LAB-1", "name": "DSP & Signal Processing Lab", "building": "Electronics Wing", "room_type": "LAB", "lab_domain": "ECE", "capacity": 65},
    {"code": "ECE-LAB-2", "name": "VLSI & Embedded Systems Lab", "building": "Electronics Wing", "room_type": "LAB", "lab_domain": "ECE", "capacity": 65},
    {"code": "EEE-LAB-1", "name": "Power Systems Simulation Lab", "building": "Electrical Wing", "room_type": "LAB", "lab_domain": "EEE", "capacity": 65},
    {"code": "EEE-LAB-2", "name": "Electrical Machines Lab", "building": "Electrical Wing", "room_type": "LAB", "lab_domain": "EEE", "capacity": 65},
    {"code": "MECH-LAB-1", "name": "Thermal & Heat Transfer Lab", "building": "Mechanical Workshop", "room_type": "LAB", "lab_domain": "MECH", "capacity": 65},
    {"code": "MECH-LAB-2", "name": "CAD/CAM & FEA Studio", "building": "Mechanical Workshop", "room_type": "LAB", "lab_domain": "MECH", "capacity": 65},
    {"code": "CIVIL-LAB-1", "name": "Structural & Concrete Testing Lab", "building": "Civil Block", "room_type": "LAB", "lab_domain": "CIVIL", "capacity": 65},
    {"code": "CIVIL-LAB-2", "name": "Surveying & Geomatics Lab", "building": "Civil Block", "room_type": "LAB", "lab_domain": "CIVIL", "capacity": 65},
    {"code": "CHEM-LAB-1", "name": "Chemical Reaction Engg Lab", "building": "Process Block", "room_type": "LAB", "lab_domain": "CHEM", "capacity": 60},
    {"code": "CHEM-LAB-2", "name": "Mass Transfer & Unit Ops Lab", "building": "Process Block", "room_type": "LAB", "lab_domain": "CHEM", "capacity": 60},
]

SUBJECTS_DATA = [
    # CSE (5 subjects)
    {"code": "CS501", "name": "Design & Analysis of Algorithms", "dept": "CSE", "lec": 3, "lab": 2, "lab_domain": "CSE"},
    {"code": "CS502", "name": "Database Management Systems", "dept": "CSE", "lec": 3, "lab": 2, "lab_domain": "CSE"},
    {"code": "CS503", "name": "Operating Systems", "dept": "CSE", "lec": 3, "lab": 0, "lab_domain": None},
    {"code": "CS504", "name": "Computer Networks", "dept": "CSE", "lec": 3, "lab": 0, "lab_domain": None},
    {"code": "CS505", "name": "Software Engineering & AI", "dept": "CSE", "lec": 2, "lab": 0, "lab_domain": None},
    # ECE (5 subjects)
    {"code": "EC501", "name": "Digital Signal Processing", "dept": "ECE", "lec": 3, "lab": 2, "lab_domain": "ECE"},
    {"code": "EC502", "name": "VLSI System Design", "dept": "ECE", "lec": 3, "lab": 2, "lab_domain": "ECE"},
    {"code": "EC503", "name": "Analog & Digital Communication", "dept": "ECE", "lec": 3, "lab": 0, "lab_domain": None},
    {"code": "EC504", "name": "Microcontrollers & Embedded Sys", "dept": "ECE", "lec": 3, "lab": 0, "lab_domain": None},
    {"code": "EC505", "name": "Electromagnetic Field Theory", "dept": "ECE", "lec": 2, "lab": 0, "lab_domain": None},
    # EEE (5 subjects)
    {"code": "EE501", "name": "Power Systems Analysis", "dept": "EEE", "lec": 3, "lab": 2, "lab_domain": "EEE"},
    {"code": "EE502", "name": "Electrical Machines II", "dept": "EEE", "lec": 3, "lab": 2, "lab_domain": "EEE"},
    {"code": "EE503", "name": "Control Systems Engineering", "dept": "EEE", "lec": 3, "lab": 0, "lab_domain": None},
    {"code": "EE504", "name": "Power Electronics", "dept": "EEE", "lec": 3, "lab": 0, "lab_domain": None},
    {"code": "EE505", "name": "High Voltage Engineering", "dept": "EEE", "lec": 2, "lab": 0, "lab_domain": None},
    # MECH (5 subjects)
    {"code": "ME501", "name": "Applied Thermodynamics", "dept": "MECH", "lec": 3, "lab": 2, "lab_domain": "MECH"},
    {"code": "ME502", "name": "CAD/CAM & Finite Element Analysis", "dept": "MECH", "lec": 3, "lab": 2, "lab_domain": "MECH"},
    {"code": "ME503", "name": "Fluid Mechanics & Hydraulics", "dept": "MECH", "lec": 3, "lab": 0, "lab_domain": None},
    {"code": "ME504", "name": "Kinematics of Machinery", "dept": "MECH", "lec": 3, "lab": 0, "lab_domain": None},
    {"code": "ME505", "name": "Manufacturing Technology", "dept": "MECH", "lec": 2, "lab": 0, "lab_domain": None},
    # CIVIL (5 subjects)
    {"code": "CV501", "name": "Structural Analysis II", "dept": "CIVIL", "lec": 3, "lab": 2, "lab_domain": "CIVIL"},
    {"code": "CV502", "name": "Surveying & Geomatics", "dept": "CIVIL", "lec": 3, "lab": 2, "lab_domain": "CIVIL"},
    {"code": "CV503", "name": "Geotechnical Engineering", "dept": "CIVIL", "lec": 3, "lab": 0, "lab_domain": None},
    {"code": "CV504", "name": "Transportation Engineering", "dept": "CIVIL", "lec": 3, "lab": 0, "lab_domain": None},
    {"code": "CV505", "name": "Environmental Engineering", "dept": "CIVIL", "lec": 2, "lab": 0, "lab_domain": None},
    # CHEM (5 subjects)
    {"code": "CH501", "name": "Chemical Reaction Engineering", "dept": "CHEM", "lec": 3, "lab": 2, "lab_domain": "CHEM"},
    {"code": "CH502", "name": "Mass Transfer Operations", "dept": "CHEM", "lec": 3, "lab": 2, "lab_domain": "CHEM"},
    {"code": "CH503", "name": "Process Dynamics & Control", "dept": "CHEM", "lec": 3, "lab": 0, "lab_domain": None},
    {"code": "CH504", "name": "Chemical Engg Thermodynamics", "dept": "CHEM", "lec": 3, "lab": 0, "lab_domain": None},
    {"code": "CH505", "name": "Transport Phenomena", "dept": "CHEM", "lec": 2, "lab": 0, "lab_domain": None},
]

# Balanced assignments: (batch_code, subject_code, faculty_employee_id)
ASSIGNMENTS_DATA = [
    # CSE-A, CSE-B, CSE-C, CSE-D
    ("CSE-A", "CS501", "FAC-CSE-01"), ("CSE-B", "CS501", "FAC-CSE-01"),
    ("CSE-C", "CS501", "FAC-CSE-02"), ("CSE-D", "CS501", "FAC-CSE-02"),
    ("CSE-A", "CS502", "FAC-CSE-03"), ("CSE-B", "CS502", "FAC-CSE-03"),
    ("CSE-C", "CS502", "FAC-CSE-04"), ("CSE-D", "CS502", "FAC-CSE-04"),
    ("CSE-A", "CS503", "FAC-CSE-05"), ("CSE-B", "CS503", "FAC-CSE-05"),
    ("CSE-C", "CS503", "FAC-CSE-05"), ("CSE-D", "CS503", "FAC-CSE-06"),
    ("CSE-A", "CS504", "FAC-CSE-06"), ("CSE-B", "CS504", "FAC-CSE-06"),
    ("CSE-C", "CS504", "FAC-CSE-07"), ("CSE-D", "CS504", "FAC-CSE-07"),
    ("CSE-A", "CS505", "FAC-CSE-08"), ("CSE-B", "CS505", "FAC-CSE-08"),
    ("CSE-C", "CS505", "FAC-CSE-08"), ("CSE-D", "CS505", "FAC-CSE-08"),
    # ECE-A, ECE-B, ECE-C
    ("ECE-A", "EC501", "FAC-ECE-01"), ("ECE-B", "EC501", "FAC-ECE-01"), ("ECE-C", "EC501", "FAC-ECE-02"),
    ("ECE-A", "EC502", "FAC-ECE-03"), ("ECE-B", "EC502", "FAC-ECE-03"), ("ECE-C", "EC502", "FAC-ECE-02"),
    ("ECE-A", "EC503", "FAC-ECE-04"), ("ECE-B", "EC503", "FAC-ECE-04"), ("ECE-C", "EC503", "FAC-ECE-04"),
    ("ECE-A", "EC504", "FAC-ECE-05"), ("ECE-B", "EC504", "FAC-ECE-05"), ("ECE-C", "EC504", "FAC-ECE-05"),
    ("ECE-A", "EC505", "FAC-ECE-06"), ("ECE-B", "EC505", "FAC-ECE-06"), ("ECE-C", "EC505", "FAC-ECE-06"),
    # EEE-A, EEE-B, EEE-C
    ("EEE-A", "EE501", "FAC-EEE-01"), ("EEE-B", "EE501", "FAC-EEE-01"), ("EEE-C", "EE501", "FAC-EEE-02"),
    ("EEE-A", "EE502", "FAC-EEE-03"), ("EEE-B", "EE502", "FAC-EEE-03"), ("EEE-C", "EE502", "FAC-EEE-02"),
    ("EEE-A", "EE503", "FAC-EEE-04"), ("EEE-B", "EE503", "FAC-EEE-04"), ("EEE-C", "EE503", "FAC-EEE-04"),
    ("EEE-A", "EE504", "FAC-EEE-05"), ("EEE-B", "EE504", "FAC-EEE-05"), ("EEE-C", "EE504", "FAC-EEE-05"),
    ("EEE-A", "EE505", "FAC-EEE-06"), ("EEE-B", "EE505", "FAC-EEE-06"), ("EEE-C", "EE505", "FAC-EEE-06"),
    # MECH-A, MECH-B
    ("MECH-A", "ME501", "FAC-MECH-01"), ("MECH-B", "ME501", "FAC-MECH-01"),
    ("MECH-A", "ME502", "FAC-MECH-02"), ("MECH-B", "ME502", "FAC-MECH-02"),
    ("MECH-A", "ME503", "FAC-MECH-03"), ("MECH-B", "ME503", "FAC-MECH-03"),
    ("MECH-A", "ME504", "FAC-MECH-04"), ("MECH-B", "ME504", "FAC-MECH-04"),
    ("MECH-A", "ME505", "FAC-MECH-03"), ("MECH-B", "ME505", "FAC-MECH-04"),
    # CIVIL-A, CIVIL-B
    ("CIVIL-A", "CV501", "FAC-CIVIL-01"), ("CIVIL-B", "CV501", "FAC-CIVIL-01"),
    ("CIVIL-A", "CV502", "FAC-CIVIL-02"), ("CIVIL-B", "CV502", "FAC-CIVIL-02"),
    ("CIVIL-A", "CV503", "FAC-CIVIL-03"), ("CIVIL-B", "CV503", "FAC-CIVIL-03"),
    ("CIVIL-A", "CV504", "FAC-CIVIL-04"), ("CIVIL-B", "CV504", "FAC-CIVIL-04"),
    ("CIVIL-A", "CV505", "FAC-CIVIL-03"), ("CIVIL-B", "CV505", "FAC-CIVIL-04"),
    # CHEM-A, CHEM-B
    ("CHEM-A", "CH501", "FAC-CHEM-01"), ("CHEM-B", "CH501", "FAC-CHEM-01"),
    ("CHEM-A", "CH502", "FAC-CHEM-02"), ("CHEM-B", "CH502", "FAC-CHEM-02"),
    ("CHEM-A", "CH503", "FAC-CHEM-03"), ("CHEM-B", "CH503", "FAC-CHEM-03"),
    ("CHEM-A", "CH504", "FAC-CHEM-04"), ("CHEM-B", "CH504", "FAC-CHEM-04"),
    ("CHEM-A", "CH505", "FAC-CHEM-03"), ("CHEM-B", "CH505", "FAC-CHEM-04"),
]


def seed_database(db: Session, force: bool = False) -> dict:
    """Seed institutional data if empty (or wipe and re-seed when force=True)."""
    existing = db.query(models.Department).count()
    if existing > 0 and not force:
        return {"seeded": False, "message": "Database already populated"}

    if force:
        db.query(models.ActivityLog).delete()
        db.query(models.ReschedulingHistory).delete()
        db.query(models.UnavailableResource).delete()
        db.query(models.TimetableVersion).delete()
        db.query(models.ScheduleEntry).delete()
        db.query(models.Schedule).delete()
        db.query(models.FacultySubjectAssignment).delete()
        db.query(models.SubjectRequirement).delete()
        db.query(models.FacultyAvailability).delete()
        db.query(models.Subject).delete()
        db.query(models.Room).delete()
        db.query(models.Faculty).delete()
        db.query(models.Batch).delete()
        db.query(models.Department).delete()
        db.commit()

    dept_map = {}
    for d in DEPARTMENTS_DATA:
        dept = models.Department(code=d["code"], name=d["name"], head_email=d["head_email"])
        db.add(dept)
        db.flush()
        dept_map[d["code"]] = dept

    batch_map = {}
    for b in BATCHES_DATA:
        batch = models.Batch(
            code=b["code"],
            name=b["name"],
            department_id=dept_map[b["dept"]].id,
            semester=b["semester"],
            student_count=b["student_count"],
        )
        db.add(batch)
        db.flush()
        batch_map[b["code"]] = batch

    faculty_map = {}
    for f in FACULTY_DATA:
        fac = models.Faculty(
            employee_id=f["employee_id"],
            name=f["name"],
            email=f["email"],
            department_id=dept_map[f["dept"]].id,
            designation=f["designation"],
            max_weekly_hours=f["max_weekly_hours"],
            is_available=True,
        )
        db.add(fac)
        db.flush()
        faculty_map[f["employee_id"]] = fac
        for day_idx, slot_idx in f["blocked"]:
            db.add(
                models.FacultyAvailability(
                    faculty_id=fac.id,
                    day_index=day_idx,
                    slot_index=slot_idx,
                    is_available=False,
                )
            )

    for r in ROOMS_DATA:
        db.add(
            models.Room(
                code=r["code"],
                name=r["name"],
                building=r["building"],
                room_type=r["room_type"],
                lab_domain=r["lab_domain"],
                capacity=r["capacity"],
                is_available=True,
            )
        )

    subject_map = {}
    for s in SUBJECTS_DATA:
        subj = models.Subject(
            code=s["code"],
            name=s["name"],
            department_id=dept_map[s["dept"]].id,
            weekly_lecture_hours=s["lec"],
            weekly_lab_hours=s["lab"],
            lab_block_size=2,
            required_lab_domain=s["lab_domain"],
        )
        db.add(subj)
        db.flush()
        subject_map[s["code"]] = subj

    for batch_code, subj_code, fac_emp_id in ASSIGNMENTS_DATA:
        batch = batch_map[batch_code]
        subj = subject_map[subj_code]
        fac = faculty_map[fac_emp_id]
        db.add(
            models.SubjectRequirement(
                batch_id=batch.id,
                subject_id=subj.id,
                weekly_lecture_hours=subj.weekly_lecture_hours,
                weekly_lab_hours=subj.weekly_lab_hours,
            )
        )
        db.add(
            models.FacultySubjectAssignment(
                batch_id=batch.id,
                subject_id=subj.id,
                faculty_id=fac.id,
            )
        )

    db.add(
        models.ActivityLog(
            action="DATABASE_SEEDED",
            category="DATA",
            message="Seeded 6 departments, 16 divisions (4 CSE, 3 ECE, 3 EEE, 2 MECH, 2 CIVIL, 2 CHEM), 32 faculty, 30 subjects, and 25 rooms.",
            severity="SUCCESS",
        )
    )
    db.commit()
    return {
        "seeded": True,
        "departments": len(DEPARTMENTS_DATA),
        "batches": len(BATCHES_DATA),
        "faculty": len(FACULTY_DATA),
        "rooms": len(ROOMS_DATA),
        "subjects": len(SUBJECTS_DATA),
        "assignments": len(ASSIGNMENTS_DATA),
    }

