from django.urls import path
from . import views

app_name = 'conference'

urlpatterns = [
    path('', views.ConferenceLandingView.as_view(), name='landing'),
    path('report/', views.ConferenceReportView.as_view(), name='report'),
    path('speakers/', views.SpeakersView.as_view(), name='speakers'),
    path('abstract/submit/', views.AbstractSubmissionView.as_view(), name='abstract_submit'),
    path('abstract/submitted/', views.AbstractSuccessView.as_view(), name='abstract_success'),
    # Abstract review (staff + allowlisted email exceptions via magic link)
    path('staff/abstracts/', views.abstract_list, name='abstract_list'),
    path('staff/abstracts/<int:pk>/', views.abstract_detail, name='abstract_detail'),
    path('staff/abstracts/<int:pk>/download/', views.abstract_download, name='abstract_download'),
    path('abstracts/access/', views.abstract_access, name='abstract_access'),
    path('abstracts/access/login/<uuid:token>/', views.abstract_reviewer_login, name='abstract_reviewer_login'),
    path('abstracts/access/logout/', views.abstract_reviewer_logout, name='abstract_reviewer_logout'),
    path('register/', views.RegistrationView.as_view(), name='register'),
    path('register/stakeholder/<uuid:token>/', views.StakeholderRegistrationView.as_view(), name='stakeholder_register'),
    path('register/success/', views.RegistrationSuccessView.as_view(), name='registration_success'),
    path('payment/verify/<str:ticket_id>/', views.payment_verify, name='payment_verify'),
    path('payment/verification/', views.payment_verification, name='payment_verification'),
    path('payment/verification/login/<str:token>/', views.payment_verification_login, name='payment_verification_login'),
    path('payment/verification/logout/', views.payment_verification_logout, name='payment_verification_logout'),
    path('ticket/<str:ticket_id>/', views.ticket_verify, name='ticket_verify'),
    path('attendance/confirm/<str:token>/', views.attendance_confirm, name='attendance_confirm'),
    path('accreditation/', views.accreditation, name='accreditation'),
    path('accreditation/login/<str:token>/', views.accreditation_login, name='accreditation_login'),
    path('accreditation/logout/', views.accreditation_logout, name='accreditation_logout'),
    path('programme/', views.ProgramView.as_view(), name='program'),
    path('exhibitors/', views.ExhibitorsView.as_view(), name='exhibitors'),
    path('exhibitors/register/', views.ExhibitorRegistrationView.as_view(), name='exhibitor_register'),
    path('exhibitors/register/success/', views.ExhibitorRegistrationSuccessView.as_view(), name='exhibitor_register_success'),
    path('exhibitors/payment/verify/<uuid:token>/', views.exhibitor_payment_verify, name='exhibitor_payment_verify'),
    path('exhibitors/showcase/<uuid:token>/', views.ExhibitorShowcaseView.as_view(), name='exhibitor_showcase'),
    path('exhibitors/showcase/<uuid:token>/delete/<int:pk>/', views.exhibitor_showcase_delete, name='exhibitor_showcase_delete'),
    path('api/category-fee/<int:category_id>/', views.category_fee_api, name='category_fee_api'),
    path('content/save/', views.save_content_block, name='save_content'),
    path('content/photo/', views.save_content_photo, name='save_content_photo'),
]
