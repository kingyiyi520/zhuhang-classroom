def create_patient_record(name, diagnoses=[]):
    diagnoses.append(f"{name}_initial_check")
    return {"name": name, "diagnoses": diagnoses}

patient_a = create_patient_record("Alice")
patient_b = create_patient_record("Bob")
patient_c = create_patient_record("Charlie")

print(patient_a)
print(patient_b)
print(patient_c)