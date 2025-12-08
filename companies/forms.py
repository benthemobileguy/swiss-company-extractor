from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

class CustomLoginForm(AuthenticationForm):
    """Custom login form with enhanced styling"""
    
    username = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Username',
            'required': True,
            'autofocus': True
        })
    )
    
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Password',
            'required': True
        })
    )
    
    remember_me = forms.BooleanField(
        required=False,
        initial=False,
        widget=forms.CheckboxInput(attrs={
            'class': 'form-check-input'
        })
    )

class CustomUserCreationForm(UserCreationForm):
    """Custom user creation form for admin registration"""
    
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Email address'
        })
    )
    
    first_name = forms.CharField(
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'First name'
        })
    )
    
    last_name = forms.CharField(
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Last name'
        })
    )
    
    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')
        
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Username'})
        self.fields['password1'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Password'})
        self.fields['password2'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Confirm Password'})
    
    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise ValidationError("A user with this email already exists.")
        return email
    
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        user.is_staff = True  # Make user a staff member
        if commit:
            user.save()
        return user

class CompanySearchForm(forms.Form):
    """Enhanced search form for companies"""
    
    ANNOUNCEMENT_CHOICES = [
        ('', 'All Types'),
        ('registration', 'New Registrations'),
        ('modification', 'Modifications'),
        ('dissolution', 'Dissolutions'),
        ('other', 'Other'),
    ]
    
    CANTON_CHOICES = [
        ('', 'All Cantons'),
        ('ZH', 'Zurich'), ('BE', 'Bern'), ('LU', 'Lucerne'),
        ('UR', 'Uri'), ('SZ', 'Schwyz'), ('OW', 'Obwalden'),
        ('NW', 'Nidwalden'), ('GL', 'Glarus'), ('ZG', 'Zug'),
        ('FR', 'Fribourg'), ('SO', 'Solothurn'), ('BS', 'Basel-Stadt'),
        ('BL', 'Basel-Landschaft'), ('SH', 'Schaffhausen'), ('AR', 'Appenzell Ausserrhoden'),
        ('AI', 'Appenzell Innerrhoden'), ('SG', 'St. Gallen'), ('GR', 'Graubünden'),
        ('AG', 'Aargau'), ('TG', 'Thurgau'), ('TI', 'Ticino'),
        ('VD', 'Vaud'), ('VS', 'Valais'), ('NE', 'Neuchâtel'),
        ('GE', 'Geneva'), ('JU', 'Jura'),
    ]
    
    search_query = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Search companies, UIDs, or cities...',
            'autocomplete': 'off'
        })
    )
    
    announcement_type = forms.ChoiceField(
        required=False,
        choices=ANNOUNCEMENT_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    canton = forms.ChoiceField(
        required=False,
        choices=CANTON_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    date_from = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date'
        })
    )
    
    date_to = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date'
        })
    )
    
    def clean(self):
        cleaned_data = super().clean()
        date_from = cleaned_data.get('date_from')
        date_to = cleaned_data.get('date_to')
        
        if date_from and date_to and date_from > date_to:
            raise ValidationError("Start date must be before end date.")
        
        return cleaned_data