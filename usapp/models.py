from django.db import models
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
import uuid
from django.contrib.postgres.fields import JSONField  # Django >=3.1 can use models.JSONField
from django.utils import timezone
from django.contrib.auth.hashers import make_password, check_password
import secrets
import string

class SchoolUserManager(BaseUserManager):
    def create_user(self, email, school_name, password=None, **extra_fields):
        if not email:
            raise ValueError('Email is required')
        
        email = self.normalize_email(email)
        
        # ✅ FIX: school_id generation logic ko yahan confirm karein
        if not extra_fields.get('school_id'):
            # Random 8 characters (Digits + Uppercase) generate karein
            alphabet = string.ascii_uppercase + string.digits
            random_id = ''.join(secrets.choice(alphabet) for i in range(8))
            extra_fields['school_id'] = random_id

        extra_fields.setdefault('role', 2) # Aapka static role id 2

        user = self.model(
            email=email, 
            school_name=school_name, 
            **extra_fields
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, school_name, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        return self.create_user(email, school_name, password, **extra_fields)

class SchoolUser(AbstractBaseUser, PermissionsMixin):
    school_name = models.CharField(max_length=100)
    # ✅ Unique=True rakhein, lekin check karein ki generate sahi ho raha hai
    school_id = models.CharField(max_length=20, unique=True) 
    email = models.EmailField(unique=True)
    role = models.SmallIntegerField(default=2) # Aapka DB smallint hai
    
    is_active = models.BooleanField(default=False)
    is_staff = models.BooleanField(default=False)
    created_on = models.DateTimeField(auto_now_add=True)

    objects = SchoolUserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['school_name']

    def __str__(self):
        return f"{self.school_name} ({self.school_id})"


class SchoolClass(models.Model):
    name = models.CharField(max_length=100)
    school = models.ForeignKey(
        SchoolUser,
        on_delete=models.CASCADE,
        related_name="classes"
    )
    created_on = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.school.school_name})"


class Section(models.Model):
    name = models.CharField(max_length=100)
    school = models.ForeignKey(
        SchoolUser,
        on_delete=models.CASCADE,
        related_name="sections"  # ✅ changed from "classes" → "sections"
    )
    school_class = models.ForeignKey(
        SchoolClass,
        on_delete=models.CASCADE,
        related_name="sections"
    )
    created_on = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} - {self.school_class.name}"


class Student(models.Model):
    photo = models.ImageField(upload_to='students/photos/', null=True, blank=True)
    # --- Personal Information ---
    academic_year = models.CharField(max_length=50, blank=True, null=True)
    admission_number = models.CharField(max_length=50, unique=True, blank=True, null=True)
    admission_date = models.DateField(null=True, blank=True)
    student_id = models.CharField(max_length=50, blank=True, null=True)
    status = models.CharField(max_length=50, blank=True, null=True)
    first_name = models.CharField(max_length=100, blank=True, null=True)
    middle_name = models.CharField(max_length=100, blank=True, null=True)
    last_name = models.CharField(max_length=100, blank=True, null=True)
    grade = models.CharField(max_length=100, blank=True, null=True)
    status = models.CharField(max_length=100, blank=True, null=True)
    section = models.CharField(max_length=100, blank=True, null=True)
    gender = models.CharField(max_length=100, blank=True, null=True)
    house = models.CharField(max_length=100, blank=True, null=True)
    religion = models.CharField(max_length=100, blank=True, null=True)
    primary_contact = models.CharField(max_length=20, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    date_of_birth = models.DateField(null=True, blank=True)

    # --- School relation ---
    school = models.ForeignKey('SchoolUser', on_delete=models.CASCADE, related_name='students')

    created_on = models.DateTimeField(auto_now_add=True)

    # --- Parents & Guardian ---
    father_name = models.CharField(max_length=200, blank=True, null=True)
    father_email = models.EmailField(blank=True, null=True)
    father_phone = models.CharField(max_length=20, blank=True, null=True)
    father_occupation = models.CharField(max_length=100, blank=True, null=True)

    mother_name = models.CharField(max_length=200, blank=True, null=True)
    mother_email = models.EmailField(blank=True, null=True)
    mother_phone = models.CharField(max_length=20, blank=True, null=True)
    mother_occupation = models.CharField(max_length=100, blank=True, null=True)

    guardian_relation = models.CharField(max_length=200, blank=True, null=True)
    guardian_phone = models.CharField(max_length=100, blank=True, null=True)
    guardian_email = models.CharField(max_length=100, blank=True, null=True)
    guardian_occupation = models.CharField(max_length=100, blank=True, null=True)
    guardian_address = models.CharField(max_length=100, blank=True, null=True)

    # --- Siblings (flexible) ---
    # Each sibling stored as dict: {"name": "...", "roll_no": "...", "admission_no": "...", "class": <id or name>}
    siblings = models.JSONField(default=list, blank=True)  # uses Postgres jsonb

    # --- Address ---
    current_address1 = models.CharField(max_length=200, blank=True, null=True)
    current_address2 = models.CharField(max_length=200, blank=True, null=True)
    current_city = models.CharField(max_length=200, blank=True, null=True)
    current_state = models.CharField(max_length=200, blank=True, null=True)
    current_zipcode = models.CharField(max_length=200, blank=True, null=True)
    
    
    permanent_address1 = models.CharField(max_length=200, blank=True, null=True)
    permanent_address2 = models.CharField(max_length=200, blank=True, null=True)
    permanent_city = models.CharField(max_length=200, blank=True, null=True)
    permanent_state = models.CharField(max_length=200, blank=True, null=True)
    permanent_zipcode = models.CharField(max_length=200, blank=True, null=True)



    # --- Medical History ---
    allergies = models.JSONField(default=list, blank=True)    # list of strings
    medical_report_1 = models.FileField(upload_to='students/documents/', null=True, blank=True)
    medical_report_2 = models.FileField(upload_to='students/documents/', null=True, blank=True)
    medical_report_3 = models.FileField(upload_to='students/documents/', null=True, blank=True)

    # --- Previous School ---
    previous_school_name = models.CharField(max_length=255, blank=True, null=True)
    previous_school_phone = models.CharField(max_length=255, blank=True, null=True)
    previous_school_address = models.TextField(blank=True, null=True)

    # --- Other Details / Bank ---
    bank_name = models.CharField(max_length=200, blank=True, null=True)
    account_number = models.CharField(max_length=200, blank=True, null=True)
    routing_number = models.CharField(max_length=50, blank=True, null=True)
    other_info = models.TextField(blank=True, null=True)

    # --- UI tag lists (languages etc.) ---
    languages = models.JSONField(default=list, blank=True)  # e.g. ["English","Spanish"]

     # Add login fields (similar to Teacher)
    login_email = models.EmailField(blank=True, null=True, unique=True)
    password_hash = models.CharField(max_length=255, blank=True, null=True)

    # ... rest of fields & methods ...

    def set_password(self, raw_password):
        """
        Hash and store a password for student.
        """
        self.password_hash = make_password(raw_password)

    def check_password(self, raw_password):
        """
        Verify raw_password against stored hash. Returns True/False.
        """
        if not self.password_hash:
            return False
        return check_password(raw_password, self.password_hash)
    
    @property
    def is_authenticated(self):
        return True
    
    @property
    def is_student(self):
        return True

    def __str__(self):
        return f"{self.first_name or ''} {self.last_name or ''} ({self.admission_number or 'no_adm'})"


class StudentAuthToken(models.Model):
    """
    Simple token for student authentication. We will send this token once at login.
    """
    student = models.OneToOneField(Student, on_delete=models.CASCADE, related_name='auth_token')
    key = models.CharField(max_length=40, unique=True, db_index=True)
    created = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.key:
            self.key = secrets.token_hex(20)
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"Token for {self.student} : {self.key}"


        
class Teacher(models.Model):
    # media
    photo = models.ImageField(upload_to='teachers/photos/', null=True, blank=True)

    # Basic / Personal
    teacher_id = models.CharField(max_length=255, unique=True, blank=True, null=True)
    first_name = models.CharField(max_length=255, blank=True, null=True)
    middle_name = models.CharField(max_length=255, blank=True, null=True)
    last_name = models.CharField(max_length=255, blank=True, null=True)

    # employment / school
    gender = models.CharField(max_length=255, blank=True, null=True)
    grade = models.CharField(max_length=255, blank=True, null=True)   # class/grade they teach or homeroom
    subjects = models.JSONField(default=list, blank=True)  # e.g. ["Maths","Science"]
    date_of_joining = models.DateField(null=True, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    marital_status = models.CharField(max_length=255, blank=True, null=True)

    # contact
    primary_contact = models.CharField(max_length=255, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)

    login_email = models.EmailField(blank=True, null=True, unique=True)  # teacher login email
    password_hash = models.CharField(max_length=255, blank=True, null=True)  # hashed password

    assigned_classes = models.ManyToManyField('SchoolClass', blank=True, related_name='teachers')

    # languages / other
    languages = models.JSONField(default=list, blank=True)  # TagInput: ["English","Arabic"]
    qualification = models.CharField(max_length=255, blank=True, null=True)
    work_experience = models.CharField(max_length=255, blank=True, null=True)

    # addresses
    address = models.CharField(max_length=255, blank=True, null=True)
    permanent_address = models.CharField(max_length=255, blank=True, null=True)

    # documents
    resume = models.FileField(upload_to='teachers/documents/', null=True, blank=True)
    joining_letter = models.FileField(upload_to='teachers/documents/', null=True, blank=True)
    id_upload = models.FileField(upload_to='teachers/documents/', null=True, blank=True)

    # status / notes
    status = models.CharField(max_length=255, blank=True, null=True)
    notes = models.TextField(blank=True, null=True)

    # time off / leaves - keep as simple charfields or JSON depending on desired shape
    medical_leaves = models.PositiveIntegerField(null=True, blank=True)
    vacation_leaves = models.PositiveIntegerField(null=True, blank=True)
    maternity_leaves = models.PositiveIntegerField(null=True, blank=True)
    sick_leaves = models.PositiveIntegerField(null=True, blank=True)

    # relation to school (use same SchoolUser as Student)
    school = models.ForeignKey('SchoolUser', on_delete=models.CASCADE, related_name='teachers')

    created_on = models.DateTimeField(auto_now_add=True)

    def set_password(self, raw_password):
        self.password_hash = make_password(raw_password)

    def check_password(self, raw_password):
        if not self.password_hash:
            return False
        return check_password(raw_password, self.password_hash)
    
    @property
    def is_authenticated(self):
        return True

    @property
    def is_teacher(self):
        return True


    def __str__(self):
        return f"{self.first_name or ''} {self.last_name or ''} ({self.teacher_id or 'no_tid'})"



class TeacherAuthToken(models.Model):
    """
    Simple token for teacher authentication. We will send this token once at login.
    """
    teacher = models.OneToOneField(Teacher, on_delete=models.CASCADE, related_name='auth_token')
    key = models.CharField(max_length=40, unique=True, db_index=True)
    created = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.key:
            self.key = secrets.token_hex(20)
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"Token for {self.teacher} : {self.key}"

class StudentResult(models.Model):
    PASS_TEXT = "Pass"
    FAIL_TEXT = "Fail"

    student = models.ForeignKey("Student", on_delete=models.CASCADE, related_name="results")
    exam_name = models.CharField(max_length=200)
    # subjects: list of dicts: [{"subjectName":"English","maxMarks":100,"minMarks":35,"obtainedMarks":65}, ...]
    subjects = models.JSONField(default=list, blank=True)

    total_marks = models.IntegerField(default=0)          # sum of maxMarks
    marks_obtained = models.IntegerField(default=0)       # sum of obtainedMarks
    percentage = models.FloatField(default=0.0)
    result = models.CharField(max_length=10, default=PASS_TEXT)  # Pass / Fail

    created_on = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_on"]

    def __str__(self):
        return f"{self.student} - {self.exam_name} ({self.created_on.date()})"

    def calculate_totals(self):
        total = 0
        obtained = 0
        overall_pass = True

        # subjects may be list of dicts; be defensive with types
        for sub in (self.subjects or []):
            try:
                maxm = int(sub.get("maxMarks", 0))
            except Exception:
                maxm = 0
            try:
                obt = int(sub.get("obtainedMarks", 0))
            except Exception:
                obt = 0
            try:
                minm = int(sub.get("minMarks", 0))
            except Exception:
                minm = 0

            total += maxm
            obtained += obt

            # If student scored below subject min => fail
            if minm and obt < minm:
                overall_pass = False

        self.total_marks = total
        self.marks_obtained = obtained
        self.percentage = (obtained / total * 100) if total > 0 else 0.0
        self.result = self.PASS_TEXT if overall_pass else self.FAIL_TEXT

    def save(self, *args, **kwargs):
        # compute before saving
        self.calculate_totals()
        super().save(*args, **kwargs)


class RecitationLog(models.Model):

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("in progress", "In Progress"),
        ("completed", "Completed"),
    ]

    QUALITY_CHOICES = [
        ("poor", "Poor"),
        ("average", "Average"),
        ("good", "Good"),
        ("excellent", "Excellent"),
    ]

    # -------- Student --------
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="recitations",
        blank=True,
        null=True
    )

    # -------- LESSON ASSIGNMENT by Teacher --------
    surah_name = models.CharField(max_length=100, blank=True, null=True)

    start_verse = models.IntegerField(blank=True, null=True)
    end_verse = models.IntegerField(blank=True, null=True)
    juz_number = models.IntegerField(blank=True, null=True)
    assigned_date = models.DateField(blank=True, null=True)


    expected_minutes = models.IntegerField(blank=True, null=True)

    # Auto Sum of total verses (assigned)
    total_verses = models.IntegerField(blank=True, null=True)

    lesson_notes = models.TextField(blank=True, null=True)

    assigned_on = models.DateField(auto_now_add=True, blank=True, null=True)

    # -------- STUDENT PERFORMANCE UPDATE --------
    memorized_verses = models.IntegerField(blank=True, null=True)
    percent = models.IntegerField(blank=True, null=True)

    quality = models.CharField(
        max_length=20,
        choices=QUALITY_CHOICES,
        blank=True,
        null=True
    )

    teacher_feedback = models.TextField(blank=True, null=True)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending",
        blank=True,
        null=True
    )

    updated_on = models.DateTimeField(auto_now=True, blank=True, null=True)

    class Meta:
        ordering = ["-assigned_on"]

    # -------- AUTO CALCULATIONS --------
    def save(self, *args, **kwargs):

        # Assign total verses automatically
        if self.start_verse and self.end_verse:
            self.total_verses = self.end_verse - self.start_verse + 1

        # Auto calculate percent of memorization
        if self.total_verses and self.memorized_verses is not None:
            try:
                self.percent = int((self.memorized_verses / self.total_verses) * 100)
            except:
                self.percent = None

        # Auto update status
        if self.total_verses and self.memorized_verses is not None:
            if self.memorized_verses >= self.total_verses:
                self.status = "completed"
            elif self.memorized_verses > 0:
                self.status = "in progress"
            else:
                self.status = "pending"

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student} - {self.surah_name} {self.start_verse}-{self.end_verse}"
                           



class StudentLeave(models.Model):
    LEAVE_TYPES = [

    ("vacation", "Vacation"),

    ("doctor_visit", "Doctor Visit"),

    ("illness", "Illness"),

    ("religious", "Religious"),

    ("mental_health", "Mental Health Day"),

    ("other", "Other"),
]

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="leaves", blank=True, null=True)
    leave_type = models.CharField(max_length=20, choices=LEAVE_TYPES, blank=True, null=True)
    start_date = models.DateField(blank=True, null=True)
    end_date = models.DateField(blank=True, null=True)

    no_of_days = models.IntegerField(default=0, blank=True, null=True)
    applied_on = models.DateField(auto_now_add=True, blank=True, null=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending", blank=True, null=True)
    reason = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ["-applied_on"]

    def save(self, *args, **kwargs):
        # compute no_of_days if dates provided
        if self.start_date and self.end_date:
            diff = (self.end_date - self.start_date).days + 1
            self.no_of_days = diff if diff > 0 else 1
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student.first_name or ''} Leave ({self.leave_type})"


class StudentAttendance(models.Model):
    ATTENDANCE_CHOICES = [
        ("present", "Present"),
        ("absent", "Absent"),
        ("late", "Late"),
        ("halfday", "Half Day"),
        ("holiday", "Holiday"),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="attendance", blank=True, null=True)
    date = models.DateField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=ATTENDANCE_CHOICES, blank=True, null=True)

    updated_at = models.DateTimeField(auto_now=True, blank=True, null=True)

    class Meta:
        ordering = ["-date"]
        unique_together = ("student", "date")

    def __str__(self):
        return f"{self.student.first_name or ''} - {self.date} ({self.status})"


class SchoolSubscription(models.Model):
    # School User hamesha hona chahiye isliye isko null nahi rakha hai
    school = models.OneToOneField(SchoolUser, on_delete=models.CASCADE)
    
    stripe_customer_id = models.CharField(max_length=255, blank=True, null=True)
    stripe_subscription_id = models.CharField(max_length=255, blank=True, null=True)
    
    # Pre-payment info aur history
    plan_name = models.CharField(max_length=100, help_text="e.g. Premium Plan", blank=True, null=True)
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True) 
    currency = models.CharField(max_length=10, default="INR", blank=True, null=True)
    
    status = models.CharField(max_length=50, blank=True, null=True) # 'active', 'canceled'
    expiry_date = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        school_name = self.school.school_name if self.school else "Unknown School"
        return f"{school_name} - {self.plan_name or 'No Plan'}"



# 1. Student-Teacher Communication (Messages)
class Communication(models.Model):
    sender_type = models.CharField(max_length=10, choices=[('teacher', 'Teacher'), ('student', 'Student')])
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, related_name='messages')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='messages')
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

# 2. Subject Model
class Subject(models.Model):
    name = models.CharField(max_length=100)
    school = models.ForeignKey(SchoolUser, on_delete=models.CASCADE)
    created_on = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

# 3. Class Schedule / Routine
class ClassRoutine(models.Model):
    DAYS = [
        ('monday', 'Monday'), ('tuesday', 'Tuesday'), ('wednesday', 'Wednesday'),
        ('thursday', 'Thursday'), ('friday', 'Friday'), ('saturday', 'Saturday'), ('sunday', 'Sunday')
    ]
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE)
    section = models.ForeignKey(Section, on_delete=models.CASCADE)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE)
    day = models.CharField(max_length=15, choices=DAYS)
    start_time = models.TimeField()
    end_time = models.TimeField()
    room_number = models.CharField(max_length=50, blank=True, null=True)

# 4. Examination (Exam definition)
class Examination(models.Model):
    name = models.CharField(max_length=100) # e.g. "Final Term 2026"
    school = models.ForeignKey(SchoolUser, on_delete=models.CASCADE)
    start_date = models.DateField()
    end_date = models.DateField()
    created_on = models.DateTimeField(auto_now_add=True)

# 5. Exam Schedule (Date sheet)
class ExamSchedule(models.Model):
    exam = models.ForeignKey(Examination, on_delete=models.CASCADE, related_name='schedules')
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    exam_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()        



class SchoolProfile(models.Model):
    school_user = models.OneToOneField(SchoolUser, on_delete=models.CASCADE, related_name='profile')
    
    # Branding
    logo = models.ImageField(upload_to='school/logos/', null=True, blank=True)
    banner = models.ImageField(upload_to='school/banners/', null=True, blank=True)
    
    # Detailed Information
    about_us = models.TextField(blank=True, null=True)
    established_year = models.IntegerField(null=True, blank=True)
    website = models.URLField(max_length=255, blank=True, null=True)
    
    # Contact (as requested, only numeric for phone)
    contact_phone = models.CharField(max_length=20, blank=True, null=True) 
    alternate_phone = models.CharField(max_length=20, blank=True, null=True)
    address_line_1 = models.CharField(max_length=255, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    zip_code = models.CharField(max_length=20, blank=True, null=True)

    updated_on = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Profile of {self.school_user.school_name}"    