from encodings.quopri_codec import quopri_encode
from enum import nonmember
from multiprocessing import process

print("hello my 1st project")

#my 1st project (strings)
print("family! :)")
first_name = ("syed Abdus Samee")
print(f"hello iam {first_name}")
food = ("CHICKEN DUM BIRYANI")
print(f"i like {food}")
second_name = ("Fareeha")
print(f"pretty = {second_name}")
name = ("safiya")
print(f"tasty cooking = {name}")
answer = ("Syed fareeha Nikath")
print(f"kon sabse jyada roblox khelte = {answer}")
answer1 = ("Syed Faseeha Anjum")
print(f"kon sabse jyada phone dhekte = {answer1}")
papa = ("Syed Munvar Ali")
print(f"kise sabsi jyada BP hei = {papa}")
samee_name = ("good boy")
print(f"iam a {samee_name}")

#integers

age = 17
quantity = 10
members = 5

print(f"iam {age} years old")
print(f"i would like to buy {quantity} kg of CHICKEN DUM BIRYANI")
print(f"i have {members} members in my family")

#floats
percentage = 96.6
hit = 99.9999

print(f"i got {percentage}% in my IPE exam")
print(f"this will kill {hit}% germs in your hands")

#boolean
student1 = True

print(f"are you a student?: {student1}")

#another method for boolean
student = True

if student:
    print("you are a student")
else:
    print("you are not a student")

member = True

if member:
    print("you belong in this family")
else:
    print("you dont belong in this family")


print("AMMI'S love")
love = ("AMMI")
print(f"i love {love}")

#typecasting : used to convert codes from strings to boolean or boolean to floats or floats to integeres and like this
#two ways 1.explicit and 2. implicit


#typecasting:(explicit)

name = "va"
age = 10
gpa = 0.1
employed = True

age = float(age)                #integer(int) to float
print(age)

gpa = int(gpa)                  #float to int
print(gpa)

name = bool(name)               #the bool show false in two cases 1.when age is bool and it's 0.
print(name)                                                      # 2. when nouthing is written in string (even with space it shows true)

print(type(name))                 #for checking
#implicit: turns te results automatically

x =7
y = 7

x = x*y
print(x)

# arithmetic operations
friends = 9

# friends = friends + 9                        :
# friends += 9                                 : both give the same results and same goes for all
# friends  *= 9
# friends /= 9
# friends -= 9
# friends **= 2                         # power it's same as 9^2
result = friends % 3                 # % <----- this will act as a modules ( in simple way its used to divide the give ammount)
print(result)

# built in function

x = 23.98
y = 62
z = 198

# round(x)      a roundoff value
# min (x, y, z)     minimum
# max(x, y, z)        max
# pow(x, 4)      power the function
# abs(x)        absolute value

final = round(pow(x, 4))
print(final)

# import math

import math

x = 9.9

print(math.pi)
print(math.e)

# result = math.sqrt(x)        #sqrt = square root
# result = math.ceil(x)          # ceil = roundind a number up ( which is if x= 9.1 it shows 10)
# result = math.floor(x)            # floor = roundind a number down ( which is if x= 9.9 it shows 9)
result = math.floor(x)

print(result)

# if = Do some code IF condition is True
# else = Do something else if above condition/s are False
# elif = to give further comands

# logical operators = used on conditional statements

#              and = checks two or more conditions are True
#               or = checks if at least one condition is True
#              not = True if condition is False, and vice versa

# conditional expression = A one-line shortcut for the if-else statement (ternary operator)
#                                             Print or assign one of two values based on a condition
#                                             X if condition else y

access = "ADMIN"
print("full access" if access == "ADMIN" else "limited access")

# STRING METHODS
# ______________________________
# name = input("Enter your name: ")
# phone_number = input(int("Enter your phone #: "))

# length = len(name)                    ---> to find the length of the input
# index = name.find(" ")                ----->   to find the letter or spaces or anyt thing in the input(if there is nothing to find the result is -1)
# name = name.capitalize()              -----> to write the first letter in capital
# name = name.upper()                   ------> to write all letters in capital
# name = name.lower()                   ------> to write all letters as small
# result = name.isdigit()               ------> only numbers are counted or else it shows false
# result = name.isalpha()               ------> only letters are counted or else it shows false
# result = phone_number.count(" ")      ------> to count any type of characters in the given input
# phone_number = phone_number.replace("-", "")      ------> to replace one character with other

# _______________________________________________________________________________________________________________

# indexing = accessing elements of a sequence using [] (indexing operator)
#                     [start : end : step]



# print(credit_number[0])                -------> prints the first digit or anything at the start
# print(credit_number[0:4])              -------> from first to fourth
# print(credit_number[:4])               -------> same ^
# print(credit_number[4:8])              -------> from 4th to 8th
# print(credit_number[4:])               -------> from 4th to the end
# print(credit_number[-1])               -------> same^
# print(credit_number[-4:])              -------> - means from the end its 4th digit from the end
# print(credit_number[::2])              -------> prints all the digits in 2nd place
# print(credit_number[::3])              -------> prints all the digits in 3rd place

# --------------------------------------------------------------------------------------------------------------------

# format specifiers = {:flags} format a value based on what flags are inserted

# .(number)f = round to that many decimal places
# :(number) = allocate that many spaces
# :0(number) = allocate and zero pad that many spaces
# :< = left justify
# :> = right justify
# :^ = center align
# :+ = use a plus sign to indicate positive value
# := = place sign to leftmost position
# :  = insert a space before positive numbers
# :, = comma separator
# :% = percentage format






#while loop = perform some code WHILE some condition remains true


#---------------------------------------------------------------------------------------------------------------------------

# for loops = execute a block of code a fixed number of times.
#                     You can iterate over a range, string, sequence, etc.


for x in range(1,11):
    if x == 13:                                 # with this command we can skip the num = 13 includng continue
        continue
    print(x, end=" ")
print("\n")
# -------------------------------------------------------------------------------------------------------------------------
# nested loop = A loop within another loop (outer, inner)
#                          outer loop:
#                              inner loop:

#-----------------------------------------------------------------------------------------------------------------------

# collection = single "variable" used to store multiple viwes
#   List  = [] ordered and changeable. Duplicates OK
#   Set   = {} unordered and immutable, but Add/Remove OK. NO duplicates
#   Tuple = () ordered and unchangeable. Duplicates OK. FASTER

fruits = {"safia begam tara"}

# fruits.clear()                        # to clear all the elements
# fruits.sort()                              # to write the list in order
# fruits.insert(3, "orange")               # to add any thing to the list at any position
# fruits.remove("apple")                             # to remove an element form tae list
# fruits.append("orange")                                  # to add an element at the end of the list
#fruits[0] = "kiwi"                         # to replace any elements
# print(dir(fruits))
# print(help(fruits))
# print("apple" in fruits)                     #it acts as a bool to show the element is in the set or not
# for fruit in fruits:
    # print(fruit)
# print(fruits[0])

print(fruits)

print()
#---------------------------------------------------------------


groceries = (("apple", "banana", "cherry"),
             ("carrot", "cucumber", "potato"),
             ("chicken", "mutton", "beef"))

print(groceries[1][0])        # this [] [] works as rows & cols
print()

for collections in groceries:
    for food in collections:
        print(food, end=" ")
    print()

print()

#num pad

num_pad = ((1, 2, 3),
           (4, 5, 6),
           (7, 8, 9),
           ("*", 0, "#"))

for row in num_pad:
    for num in row:
        print(num, end=" ")
    print()
print()


#--------------------------------------------------------------------
cart = (('orange', 'apple', 'banana'),
        ('watermelon', 'melon','grapes'))

for item in cart:
    for fruits in item:
        print(fruits, end=" ")

    print()                   # removing this input will leads the code to form in a single line

print()
#------------------------------------------------------------------
#python quiz

questions = (("where do u like to stay the most?: "),
             ("what is the best way to read?: "),
             ("what is ur fav food?: "),
             ("where do u live?: "))

options = (("A. mosque ", "B. home ","C. frd's house ","D. gaming club "),
           ("A. sleeping ", "B. sitting ","C. standing ","D. just read it anyway "),
           ("A. biryani ", "B. fish ","C. goat ","D. chicken "),
           ("A. in home ", "B. hotel ","C. hostel ","D. PG "))

answers = ("A", "B", "A", "C")
guesses = []
score = 0
Q_num = 0



# for question in questions:
#    print("---------------------------")
#    print(question)

#    for option in options[Q_num]:
#        print(option)

#    guess = input("enter your guess: ").upper()
#    guesses.append(guess)

#    if guess == answers[Q_num]:
#        score += 1
#        print("you are right!")

#    else:
#        print(f"you are wrong! {answers[Q_num]} is the right answer!")

#    Q_num += 1

#print("---------------------------")
#print("----------RESULTS----------")
#print("---------------------------")


    #print(guess, end=" ")
# #print("UR GUESSES: ", end=" ")
    # # for guess in guesses:
# print()

# print("ANSWERS: ", end=" ")
#for answer in answers:
#    print(answer, end=" ")
#print()

# score = int(score / len(questions) * 100)

# print(f"Your score is {score}%")

#-------------------------------------------------------------------------------
# dictionary =  a collection of {key:value} pairs
#                        ordered and changeable. No duplicates

capitals = {"USA": "Washington D.C.",
                    "India": "New Delhi",
                    "China": "Beijing",
                    "Russia": "Moscow"}

# print(dir(capitals))
# print(help(capitals))
# print(capitals.get("Japan"))

# if capitals.get("japan"):
#    print("That capital exists")
# else:
#    print("That capital doesn't exist")

# capitals.update({"Germany": "Berlin"})
# capitals.update({"USA": "Detroit"})
# capitals.pop("China")
# capitals.popitem()
# capitals.clear()

# keys = capitals.keys()
# for key in capitals.keys():
#   print(key)

# values = capitals.values()
# for value in capitals.values():
# print(value)

# items = capitals.items()
# for key, value in capitals.items():
#    print(f"{key}: {value}")

#-------------------------------------------------------------------------------

#------------------booking page-------------------------

# menu = {"pizza": 3.00,
#                "nachos": 4.50,
#                "popcorn": 6.00,
#                "fries": 2.50,
#                "chips": 1.00,
#                "pretzel": 3.50,
#                "soda": 3.00,
#                "lemonade": 4.25}
# cart = []
# total = 0

# print("--------- MENU ---------")
# for key, value in menu.items():
#     print(f"{key:10}: ${value:.2f}")
# print("------------------------")

# while True:
#     food = input("Select an item (q to quit): ").lower()
#     if food == "q":
#         break
#     elif menu.get(food) is not None:
#         cart.append(food)

# print("------ YOUR ORDER ------")
# for food in cart:
#     total += menu.get(food)
#     print(food, end=" ")

# print()
# print(f"Total is: ${total:.2f}")
import random

low = 1
high = 100
options = ["Rock", "Paper", "Scissors"]
cards = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']

#number = random.random()
#number = random.randint(1, 6)
#number = random.randint(low, high)
#choice = random.choice(options)
#random.shuffle(cards)
answer = random.randint(low, high)
#for card in cards:
   # print(card, end=" ")
guesses = 0
is_running = True
#print("let's play the python number guessing game")
#while is_running:
 #   guess = input(f"guess a number in between {low} and {high}: ")
  #  if guess.isdigit():
   #     guesses += 1
    #    guess = int(guess)
     #   if guess<low or guess>high:
      #      print(f"your entered guess {guess} is not in the range")
       # elif guess<answer:
        #    print(f"your entered guess {guess} is too low")
       # elif guess>answer:
        #    print(f"your entered guess {guess} is too high")
        #elif guess==answer:
         #   print(f"your entered guess {guess} is correct")

          #  print(f"you guessed guess {guess} in {guesses} guesses")
          #  is_running = False


    #elif guess.isalpha:
     #   print("your guess is invalid")
      #  print("please enter a valid input")
trials = 0
response = ("rock", "paper", "scissors")
running = True
#while running:
 #   player= None
  #  computer = random.choice(response)
   # player = input("choose in between (rock, paper, or scissors): ")
    #if player == computer:
     #   print("It's a tie")

    #elif player == "rock" and computer == "scissors":
     #   print("You win!")
    #elif player == "paper" and computer == "rock":
     #   print("You win!")
    #elif player == "scissors" and computer == "paper":
     #   print("You win!")
    #elif not player in response:
     #   print("please enter a valid input")
    #else:
     #   print("you lose!")
      #  running = False
       # trials += 1
    #if not input("choose in between (y/n) ").lower() == "y":
     #   print("thank you for playing")
      #  running = False
    #elif input("choose in between (y/n) ").lower().isalpha:
     #   print("select a valid option")
      #  running = True
    #else:
     #   running = True



#import random

dice_art = {
    1: ("┌─────────┐",
        "│         │",
        "│    ●    │",
        "│         │",
        "└─────────┘"),
    2: ("┌─────────┐",
        "│  ●      │",
        "│         │",
        "│      ●  │",
        "└─────────┘"),
    3: ("┌─────────┐",
        "│  ●      │",
        "│    ●    │",
        "│      ●  │",
        "└─────────┘"),
    4: ("┌─────────┐",
        "│  ●   ●  │",
        "│         │",
        "│  ●   ●  │",
        "└─────────┘"),
    5: ("┌─────────┐",
        "│  ●   ●  │",
        "│    ●    │",
        "│  ●   ●  │",
        "└─────────┘"),
    6: ("┌─────────┐",
        "│  ●   ●  │",
        "│  ●   ●  │",
        "│  ●   ●  │",
        "└─────────┘")
}

dice = []
total = 0
#num_of_dice = int(input("How many dice?: "))

import random
import string

chars = " " +string.ascii_letters + string.digits+string.punctuation+string.whitespace
chars = list(chars)
key = chars.copy()
random.shuffle(key)
#plain_text = input("enter your phrase: ")
cipher_text = ""

#for letter in plain_text:
 #   index = chars.index(letter)
  #  cipher_text += key[index]

#print(f"plain_text: {plain_text}")
# print(f"cipher_text: {cipher_text}")



#import random



#for die in range(num_of_dice):
 #   dice.append(random.randint(1, 6))
#for line in range(5):
   # for die in dice:
  #      print(dice_art.get(die)[line], end="")
 #   print()




#for die in dice:
 #   total += die
#print(f"total: {total}")



#DICTIONARY PRACTICE
import random
dictionary = {"synonym": "meaning",
              "insane":"mad",
              "grateful": "thankfulness"}
dictionary.update({"embarrassment": "humiliation"})
dictionary.clear()
for key, value in dictionary.items():
    print(f"{key}:{value}" )
def net_price(list_price, discount=0, tax=0.05):
   return list_price * (1 - discount) * (1 - tax)

#print(net_price(500))
#print(net_price(500, 0.1))
#print(net_price(500, 0.1, 0))

import time

#def count(end, start=0):
 #   for x in range(end+1,start):
  #      print(x)
   #     time.sleep(1)
    #print("DONE!")

#count(0,10)
def hello(greeting, title, first, last):
    print(f"{greeting} {title}{first} {last}")

hello("Hello", title="Mr.", last="John", first="James")

#---- EXAMPLE 2 ----
for number in range(1, 11):
    print(number, end=" ")
print()
print("1", "2", "3", "4", "5", sep="-")

#---- EXERCISE ----
def get_phone(country, area, first, last):
    return f"{country}-{area}-{first}-{last}"

phone_num = get_phone(country=1, area=123, first=456, last=7890)
print(phone_num)

def hasnain(**info):
    for key, value in info.items():
        print(f"{key}:{value}")
hasnain(name="hasnain",
        age=20,
        studying="btech cse",
     goodfor="nothing" )


def next_unique_year(year):
    year += 1

    while len(str(year)) != len(set(str(year))):
        year += 1

    return year


year = int(input())
print(next_unique_year(year))
def count_usable_ingredients(T, input_lines):
    count = 0
    for i in range(T):
        numbers = input_lines[i].split()
        req_quant = int(numbers[0])
        ava_quant = int(numbers[1])
        if ava_quant >= req_quant:
            count += 1
    return count
a = int(input())
b = [input() for x in range(a)]
print(count_usable_ingredients(a,b))

