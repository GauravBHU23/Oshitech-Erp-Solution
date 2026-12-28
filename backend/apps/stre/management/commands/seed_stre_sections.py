from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.stre.models import StreExam, StreExamAnswer, StreExamSession, StreQuestion, StreQuestionOption


PAPERS = {
    "3-5": {
        "Section A — Mathematics": [("What is 9 + 8?", "17", ["15", "16", "18"]), ("What is 24 ÷ 6?", "4", ["3", "5", "6"]), ("What is the perimeter of a square with side 4 cm?", "16 cm", ["8 cm", "12 cm", "20 cm"]), ("What is 3/4 of 8?", "6", ["4", "5", "7"]), ("What comes next: 3, 6, 9, 12, __?", "15", ["13", "14", "18"])],
        "Section B — Science": [("Which plant part absorbs water from soil?", "Roots", ["Flowers", "Leaves", "Fruit"]), ("What is Earth's main source of light?", "The Sun", ["The Moon", "Mars", "Clouds"]), ("At what temperature does water freeze?", "0°C", ["10°C", "50°C", "100°C"]), ("Which organ pumps blood?", "Heart", ["Lungs", "Stomach", "Brain"]), ("Which animal is a mammal?", "Whale", ["Shark", "Frog", "Crocodile"])],
        "Section C — English": [("Choose the correctly spelled word.", "Garden", ["Gardan", "Gardenn", "Gorden"]), ("What is the plural of ‘leaf’?", "Leaves", ["Leafs", "Leafes", "Leavs"]), ("Choose the opposite of ‘quiet’.", "Noisy", ["Soft", "Calm", "Silent"]), ("Which word is a verb in ‘Riya reads daily.’?", "Reads", ["Riya", "Daily", "The"]), ("Complete: We ___ ready.", "are", ["is", "am", "be"])],
        "Section D — General Knowledge & Reasoning": [("What is the capital of India?", "New Delhi", ["Mumbai", "Kolkata", "Chennai"]), ("How many days are in a week?", "7", ["5", "6", "8"]), ("Which direction is opposite to north?", "South", ["East", "West", "North-east"]), ("Complete the pattern: 2, 4, 6, 8, __.", "10", ["9", "11", "12"]), ("Which is the national animal of India?", "Bengal tiger", ["Elephant", "Lion", "Leopard"])],
    },
    "6-8": {
        "Section A — Mathematics": [("What is 15% of 200?", "30", ["15", "20", "45"]), ("Solve: 3x = 27.", "9", ["6", "8", "12"]), ("Simplify the ratio 18:24.", "3:4", ["2:3", "4:5", "6:8"]), ("What is the area of a 12 cm by 5 cm rectangle?", "60 cm²", ["17 cm²", "34 cm²", "120 cm²"]), ("What is the mean of 4, 8 and 12?", "8", ["6", "7", "10"])],
        "Section B — Science": [("Which process lets green plants make food?", "Photosynthesis", ["Respiration", "Digestion", "Fermentation"]), ("What is the SI unit of force?", "Newton", ["Joule", "Watt", "Pascal"]), ("Which particle has a negative charge?", "Electron", ["Proton", "Neutron", "Nucleus"]), ("Which gas is most abundant in Earth's atmosphere?", "Nitrogen", ["Oxygen", "Carbon dioxide", "Hydrogen"]), ("Which instrument measures temperature?", "Thermometer", ["Barometer", "Ammeter", "Compass"])],
        "Section C — English": [("Choose the correct form: She ___ to school every day.", "goes", ["go", "going", "gone"]), ("Choose the synonym of ‘rapid’.", "Quick", ["Weak", "Late", "Quiet"]), ("Identify the adjective: ‘The careful driver stopped.’", "Careful", ["Driver", "Stopped", "The"]), ("Choose the correct sentence.", "I have finished my work.", ["I has finished my work.", "I have finish my work.", "I finishing my work."]), ("What is the past tense of ‘teach’?", "Taught", ["Teached", "Teaching", "Teaches"])],
        "Section D — General Knowledge & Reasoning": [("Which is the largest planet in our solar system?", "Jupiter", ["Earth", "Mars", "Venus"]), ("How many sides does an octagon have?", "8", ["6", "7", "9"]), ("Complete: 3, 6, 12, 24, __.", "48", ["30", "36", "42"]), ("Which body conducts India's monetary policy?", "Reserve Bank of India", ["NITI Aayog", "Supreme Court", "Election Commission"]), ("If a meeting starts at 2:15 and lasts 45 minutes, when does it end?", "3:00", ["2:45", "3:15", "3:30"])],
    },
    "9-12": {
        "Section A — Mathematics": [("Solve: 2x + 5 = 19.", "7", ["5", "6", "8"]), ("What is the slope of y = 3x − 2?", "3", ["−2", "2", "−3"]), ("What is sin 30°?", "1/2", ["0", "√3/2", "1"]), ("A right triangle has legs 6 and 8. What is its hypotenuse?", "10", ["9", "12", "14"]), ("What is the probability of rolling an even number on a fair six-sided die?", "1/2", ["1/3", "2/3", "5/6"])],
        "Section B — Science": [("What is the basic structural unit of life?", "Cell", ["Tissue", "Organ", "Atom"]), ("Which law relates voltage, current and resistance?", "Ohm's law", ["Newton's law", "Faraday's law", "Boyle's law"]), ("What is the pH of a neutral solution at room temperature?", "7", ["1", "5", "14"]), ("Which molecule carries genetic information?", "DNA", ["ATP", "Glucose", "Hemoglobin"]), ("What is the approximate speed of light in vacuum?", "3 × 10⁸ m/s", ["3 × 10⁶ m/s", "3 × 10⁵ m/s", "3 × 10¹⁰ m/s"])],
        "Section C — English": [("Choose the correct reported speech: He said, ‘I am tired.’", "He said that he was tired.", ["He said that I am tired.", "He says he was tired.", "He said he is tiring."]), ("Choose the antonym of ‘scarce’.", "Abundant", ["Rare", "Limited", "Sparse"]), ("Identify the clause: ‘Although it rained, we played.’", "Although it rained", ["We played", "It played", "Rained we"]), ("Choose the correctly punctuated sentence.", "However, we continued.", ["However we, continued.", "However we continued,", "However; we, continued."]), ("Choose the correct word: The new rule will ___ everyone.", "affect", ["effect", "affects", "effected"])],
        "Section D — General Knowledge & Reasoning": [("Which institution interprets the Constitution of India?", "Supreme Court", ["Finance Commission", "NITI Aayog", "Election Commission"]), ("What is the next prime number after 29?", "31", ["33", "35", "37"]), ("If all roses are flowers and some flowers fade quickly, what must be true?", "All roses are flowers", ["All flowers are roses", "All roses fade quickly", "No roses fade"]), ("Which greenhouse gas is released by burning fossil fuels?", "Carbon dioxide", ["Helium", "Neon", "Argon"]), ("A value rises from 80 to 100. What is the percentage increase?", "25%", ["20%", "22.5%", "30%"])],
    },
    "higher": {
        "Section A — Mathematics": [("A price of ₹800 is discounted by 15%. What is the sale price?", "₹680", ["₹660", "₹700", "₹720"]), ("Solve: x² − 5x + 6 = 0.", "x = 2 or 3", ["x = −2 or −3", "x = 1 or 6", "x = −1 or −6"]), ("What is the derivative of x³?", "3x²", ["x²", "3x", "x⁴/4"]), ("What is the median of 2, 5, 9, 11, 14?", "9", ["5", "8", "11"]), ("A fair coin is tossed twice. What is the probability of two heads?", "1/4", ["1/2", "1/3", "3/4"])],
        "Section B — Science": [("Which organelle is the main site of ATP production?", "Mitochondrion", ["Ribosome", "Golgi apparatus", "Lysosome"]), ("Which principle explains buoyant force on an immersed body?", "Archimedes' principle", ["Pascal's law", "Hooke's law", "Coulomb's law"]), ("What is the hybridisation of carbon in methane?", "sp³", ["sp", "sp²", "dsp²"]), ("Which blood cells primarily transport oxygen?", "Red blood cells", ["Platelets", "White blood cells", "Plasma cells"]), ("What is the SI unit of electrical resistance?", "Ohm", ["Volt", "Ampere", "Watt"])],
        "Section C — English": [("Choose the correct sentence.", "Neither of the answers is correct.", ["Neither of the answers are correct.", "Neither answers is correct.", "Neither of answers were correct."]), ("Choose the closest meaning of ‘mitigate’.", "Lessen", ["Increase", "Delay", "Measure"]), ("Identify the passive voice: ‘The team solved the problem.’", "The problem was solved by the team.", ["The team was solving the problem.", "The problem solved the team.", "The team has a problem."]), ("Choose the correct word: Their decision had a strong ___ on costs.", "effect", ["affect", "effective", "affecting"]), ("Which is a complex sentence?", "Although it was late, they continued.", ["They arrived and sat.", "The bright red bus stopped.", "Close the door."])],
        "Section D — General Knowledge & Reasoning": [("Which body publishes India's Consumer Price Index?", "National Statistical Office", ["Reserve Bank of India", "SEBI", "Finance Commission"]), ("Find the next term: 1, 4, 9, 16, __.", "25", ["20", "24", "36"]), ("A project has 5 tasks that each take 2 days sequentially. How many days are needed?", "10", ["7", "8", "12"]), ("Which gas is the principal contributor to human-caused global warming?", "Carbon dioxide", ["Oxygen", "Nitrogen", "Helium"]), ("If A is taller than B and B is taller than C, who is shortest?", "C", ["A", "B", "Cannot determine"])],
    },
}


class Command(BaseCommand):
    help = "Replace the STRE2026 active sample paper with a 40-question, four-section shared aptitude paper."

    @transaction.atomic
    def handle(self, *args, **options):
        exam = StreExam.objects.select_for_update().filter(code="STRE2026").first()
        if exam is None:
            raise CommandError("STRE2026 was not found; no changes made.")
        if StreExamSession.objects.filter(registration__exam=exam).exists():
            raise CommandError("An exam session already exists for STRE2026; question replacement is blocked.")
        current = list(exam.questions.filter(is_active=True))
        if any(StreExamAnswer.objects.filter(question_id=q.id).exists() for q in current):
            raise CommandError("An active question has saved answers; question replacement is blocked.")

        for question in current:
            question.delete()
        order = 1
        for class_band, sections in PAPERS.items():
            for section, questions in sections.items():
                for prompt, correct, distractors in questions:
                    q = StreQuestion.objects.create(
                        exam=exam, subject="", class_band=class_band, section=section, text=prompt,
                        marks=Decimal("2.00"), order=order, is_active=True,
                    )
                    StreQuestionOption.objects.bulk_create([
                        StreQuestionOption(question=q, text=text, is_correct=(text == correct), order=i)
                        for i, text in enumerate([correct, *distractors], start=1)
                    ])
                    order += 1

        exam.total_marks = 40
        exam.online_duration_minutes = 120
        exam.negative_marking = Decimal("0.25")
        exam.section_time_limits = {
            "Section A — Mathematics": 30,
            "Section B — Science": 30,
            "Section C — English": 30,
            "Section D — General Knowledge & Reasoning": 30,
        }
        exam.online_window_start = "10:00"
        exam.online_window_end = "12:00"
        exam.exam_time = "10:00 AM – 12:00 PM"
        exam.save(update_fields=["total_marks", "online_duration_minutes", "negative_marking", "section_time_limits", "online_window_start", "online_window_end", "exam_time", "updated_at"])
        self.stdout.write(self.style.SUCCESS(f"Seeded {order - 1} class-banded questions (20 per candidate, 5 per section); 2 marks/question, -0.25 per wrong answer, 30 minutes per section, 120 minutes total."))
