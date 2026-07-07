from rest_framework import serializers
from .models import *
from django.contrib.auth import authenticate

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)

    class Meta:
        model = SchoolUser
        # 'role' field ko add karne ki zaroorat nahi agar aap manager se default 2 de rahe hain
        fields = ['id', 'email', 'school_name', 'password', 'school_id']
        read_only_fields = ['school_id']

    def validate_email(self, value):
        # Email uniqueness check (Case-insensitive)
        if SchoolUser.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value.lower()

    # ✅ YE ZAROORI HAI: Custom create method taaki manager ka create_user call ho
    def create(self, validated_data):
        return SchoolUser.objects.create_user(
            email=validated_data['email'],
            school_name=validated_data['school_name'],
            password=validated_data['password']
        )


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, data):
        user = authenticate(email=data.get('email'), password=data.get('password'))
        if not user:
            raise serializers.ValidationError("Invalid credentials")
        if not user.is_active:
            raise serializers.ValidationError("User is inactive")
        return user


class SchoolClassSerializer(serializers.ModelSerializer):
    class Meta:
        model = SchoolClass
        fields = ['id', 'name', 'school', 'created_on']
        read_only_fields = ['school', 'created_on']


class SectionSerializer(serializers.ModelSerializer):
    school_class_name = serializers.CharField(source='school_class.name', read_only=True)

    class Meta:
        model = Section
        fields = ['id', 'name', 'school', 'school_class', 'school_class_name', 'created_on']
        read_only_fields = ['school', 'created_on']


# class StudentSerializer(serializers.ModelSerializer):
#     school_class_name = serializers.CharField(source='school_class.name', read_only=True)
#     section_name = serializers.CharField(source='section.name', read_only=True)

#     class Meta:
#         model = Student
#         fields = [
#             'id', 'first_name', 'last_name', 'admission_number', 'roll_number',
#             'admission_date', 'date_of_birth', 'gender', 'email', 'primary_contact',
#             'school_class', 'school_class_name', 'section', 'section_name',
#             'status', 'school', 'created_on'
#         ]
#         read_only_fields = ['school', 'created_on', 'school_class_name', 'section_name']        



class StudentSerializer(serializers.ModelSerializer):
    school_class_name = serializers.CharField(source='school_class.name', read_only=True)
    section_name = serializers.CharField(source='section.name', read_only=True)

    # Accept a plain-text password on create/update (write-only)
    password = serializers.CharField(write_only=True, required=False, allow_blank=True, allow_null=True)

    class Meta:
        model = Student
        fields = "__all__"
        read_only_fields = ['school', 'created_on', 'school_class_name', 'section_name']

    def create(self, validated_data):
        password = validated_data.pop('password', None)
        # school is provided by view (perform_create) so it's already set there
        student = super().create(validated_data)
        if password:
            student.set_password(password)
            student.save()
        return student

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        # use default update for other fields
        instance = super().update(instance, validated_data)
        if password:
            instance.set_password(password)
            instance.save()
        return instance


class TeacherSerializer(serializers.ModelSerializer):
    # Write-only plain password (not stored directly on model)
    password = serializers.CharField(write_only=True, required=False, allow_null=True, allow_blank=True)
    # Accept assigned class IDs
    assigned_classes = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=SchoolClass.objects.all(),
        required=False,
        allow_empty=True
    )

    class Meta:
        model = Teacher
        # explicitly list fields you want exposed, or exclude internal fields
        # example below - adjust to match your Teacher model fields
        fields = [
            "id",
            "teacher_id",
            "first_name",
            "middle_name",
            "last_name",
            "login_email",
            "password",               # write-only
            "gender",
            "grade",
            "subjects",
            "date_of_joining",
            "date_of_birth",
            "primary_contact",
            "email",
            "languages",
            "qualification",
            "work_experience",
            "address",
            "permanent_address",
            "resume",
            "joining_letter",
            "id_upload",
            "status",
            "notes",
            "medical_leaves",
            "vacation_leaves",
            "maternity_leaves",
            "sick_leaves",
            "school",
            "assigned_classes",
            "created_on",
        ]
        read_only_fields = ['school', 'created_on']

    def create(self, validated_data):
        password = validated_data.pop('password', None)
        classes = validated_data.pop('assigned_classes', [])
        # school should be set by view (serializer.perform_create), but allow fallback:
        teacher = Teacher.objects.create(**validated_data)
        if password:
            teacher.set_password(password)
            teacher.save()
        if classes:
            teacher.assigned_classes.set(classes)
        return teacher

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        classes = validated_data.pop('assigned_classes', None)

        # update basic fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        if password:
            instance.set_password(password)

        instance.save()

        if classes is not None:
            instance.assigned_classes.set(classes)

        return instance            


class SubjectRowSerializer(serializers.Serializer):
    subjectName = serializers.CharField()
    maxMarks = serializers.IntegerField()
    minMarks = serializers.IntegerField()
    obtainedMarks = serializers.IntegerField()

class StudentResultSerializer(serializers.ModelSerializer):
    subjects = SubjectRowSerializer(many=True)
    student_id = serializers.IntegerField(read_only=True, source='student.id')

    class Meta:
        model = StudentResult
        fields = [
            "id",
            "student_id",
            "exam_name",
            "subjects",
            "total_marks",
            "marks_obtained",
            "percentage",
            "result",
            "created_on",
        ]
        read_only_fields = ["total_marks", "marks_obtained", "percentage", "result", "created_on", "student_id"]

    def validate_subjects(self, value):
        if not isinstance(value, list) or len(value) == 0:
            raise serializers.ValidationError("subjects must be a non-empty list")
        # optional: add additional validation per subject
        return value

    def create(self, validated_data):
        # subjects come in as list of dicts under validated_data['subjects']
        subjects = validated_data.pop("subjects", [])
        # student must be provided by view (perform_create)
        student = validated_data.pop("student", None)
        if student is None:
            raise serializers.ValidationError("student must be provided")

        sr = StudentResult.objects.create(student=student, subjects=subjects, **validated_data)
        return sr


class RecitationLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = RecitationLog
        fields = "__all__"
        read_only_fields = ["id", "student", "date", "created_on"]


class ProgressSummarySerializer(serializers.Serializer):
    todayMinutes = serializers.IntegerField()
    weeklyTotal = serializers.IntegerField()
    currentStreak = serializers.IntegerField()
    avgQuality = serializers.CharField()

    dailyActivity = serializers.ListField()
    versesPerDay = serializers.ListField()
    weeklyBreakdown = serializers.ListField()
    juzzProgress = serializers.ListField()


class StudentLeaveSerializer(serializers.ModelSerializer):
    student = serializers.PrimaryKeyRelatedField(queryset=Student.objects.all(), required=False)

    class Meta:
        model = StudentLeave
        fields = [
            "id",
            "student",
            "leave_type",
            "start_date",
            "end_date",
            "no_of_days",
            "applied_on",
            "status",
            "reason",
        ]
        read_only_fields = ["id", "no_of_days", "applied_on"]

    def validate(self, data):
        start = data.get("start_date") or getattr(self.instance, "start_date", None)
        end = data.get("end_date") or getattr(self.instance, "end_date", None)
        if start and end and start > end:
            raise serializers.ValidationError({"end_date": "end_date must be the same or after start_date."})
        return data


class StudentAttendanceSerializer(serializers.ModelSerializer):
    student = serializers.PrimaryKeyRelatedField(queryset=Student.objects.all(), required=False)

    class Meta:
        model = StudentAttendance
        fields = ["id", "student", "date", "status", "updated_at"]
        read_only_fields = ["id", "updated_at"]

class AttendanceListSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="student.first_name", read_only=True)
    student_lastname = serializers.CharField(source="student.last_name", read_only=True)
    grade = serializers.CharField(source="student.grade", read_only=True)

    class Meta:
        model = StudentAttendance
        fields = [
            "id",
            "student",
            "student_name",
            "student_lastname",
            "grade",
            "date",
            "status",
            "updated_at",
        ]


class SuperAdminSchoolSerializer(serializers.ModelSerializer):
    # Subscription status dikhane ke liye (agar model related hai)
    subscription_status = serializers.CharField(source='schoolsubscription.status', read_only=True)
    
    class Meta:
        model = SchoolUser
        fields = ['id', 'school_name', 'school_id', 'email', 'is_active', 'created_on', 'subscription_status']


class SuperAdminStudentSerializer(serializers.ModelSerializer):
    # School ka naam dikhane ke liye
    school_name = serializers.CharField(source='school.school_name', read_only=True)

    class Meta:
        model = Student
        fields = '__all__' # Isme school_name include ho jayega logic se


class SuperAdminTeacherSerializer(serializers.ModelSerializer):
    school_name = serializers.CharField(source='school.school_name', read_only=True)

    class Meta:
        model = Teacher
        fields = '__all__'


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True, min_length=6)
    confirm_password = serializers.CharField(required=True)

    def validate(self, data):
        if data["new_password"] != data["confirm_password"]:
            raise serializers.ValidationError("New password and confirm password do not match")
        return data
    

class CommunicationSerializer(serializers.ModelSerializer):
    sender_name = serializers.SerializerMethodField()
    
    class Meta:
        model = Communication
        fields = '__all__'
    
    def get_sender_name(self, obj):
        if obj.sender_type == 'teacher':
            return f"{obj.teacher.first_name} {obj.teacher.last_name}"
        return f"{obj.student.first_name} {obj.student.last_name}"

        
class SubjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subject
        fields = '__all__'
        read_only_fields = ['school']

class ClassRoutineSerializer(serializers.ModelSerializer):
    subject_name = serializers.CharField(source='subject.name', read_only=True)
    teacher_name = serializers.CharField(source='teacher.first_name', read_only=True)
    
    class Meta:
        model = ClassRoutine
        fields = '__all__'

class ExaminationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Examination
        fields = '__all__'
        read_only_fields = ['school']

class ExamScheduleSerializer(serializers.ModelSerializer):
    exam_name = serializers.CharField(source='exam.name', read_only=True)
    subject_name = serializers.CharField(source='subject.name', read_only=True)
    school_class_name = serializers.CharField(source='school_class.name', read_only=True)

    class Meta:
        model = ExamSchedule
        fields = '__all__'


class SchoolProfileSerializer(serializers.ModelSerializer):
    school_name = serializers.CharField(source='school_user.school_name', read_only=True)
    email = serializers.EmailField(source='school_user.email', read_only=True)

    class Meta:
        model = SchoolProfile
        fields = '__all__'
        read_only_fields = ['school_user']      


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()

class ResetPasswordSerializer(serializers.Serializer):
    token = serializers.CharField()
    uidb64 = serializers.CharField()
    new_password = serializers.CharField(min_length=6, write_only=True)        