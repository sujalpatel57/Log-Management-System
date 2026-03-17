from flask import Flask, render_template, request,session,redirect,url_for,g,flash
from model import db
from model import User,Log
import os
from datetime import datetime,date
import pytz
from werkzeug.security import generate_password_hash, check_password_hash
from flask_sqlalchemy import SQLAlchemy
from functools import wraps
from dotenv import load_dotenv
load_dotenv()

app = Flask(__name__)

app.config['SECRET_KEY'] =os.getenv('SECRET_KEY')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv("SQLALCHEMY_DATABASE_URI")
app.config['SQLALCHEMY_TRACK_MODIFICATIONS']= False

db.init_app(app)


#===============================================================
#                           For auth
#===============================================================


def auth_required(*roles):

    def wrapper(fun):

        @wraps(fun)
        def decorated(*args, **kwargs):

            user_id = session.get("user_id")
            if not user_id:
                flash("Please login first","error")
                return redirect(url_for("login"))

            user = User.query.get(user_id)  # relationship from Log -> User
            g.user = user

            # Role check
            if roles and user.role not in roles:
                session.clear()
                flash("You do not have permission to access this page","error")
                return redirect(url_for("login"))

            return fun(*args, **kwargs)

        return decorated

    return wrapper

#===============================================================
#                         For Index
#===============================================================

@app.route("/")
def home():
        if "user_id" in session:
            user_id= session.get('user_id')
            user=User.query.filter_by(id=user_id).first()
            if user.role=="admin":
                 return redirect(url_for("admin_dashboard"))
            else:
                return redirect(url_for("user_dashboard"))

        
        return render_template("index.html")


#===============================================================
#                         For Register
#===============================================================


@app.route("/register", methods=["GET","POST"])
def register():
    if "user_id" in session:
            user_id= session.get('user_id')
            user=User.query.filter_by(id=user_id).first()
            if user.role=="admin":
                 return redirect(url_for("admin_dashboard"))
            else:
                return redirect(url_for("user_dashboard"))

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]
        confirmpassword=request.form["confirmpassword"]
        email=request.form["email"]
        role=request.form["role"]

        if User.query.filter_by(email=email).first():
            flash("User already registered","error")
            return redirect(url_for('register'))
        if confirmpassword!=password:
            flash("Confirm password does not match with password","error")
            return redirect(url_for('register'))

        try:
            hashed_password = generate_password_hash(password, method="pbkdf2:sha256")
            user = User(name=username, password=hashed_password,email=email,role=role)
            db.session.add(user)
            db.session.commit()

            flash("User successfully registered","success")
            return redirect(url_for("login"))
        except:
            db.session.rollback()
            flash("Please enter another username and email","error")
            return render_template("register.html")
    
    return render_template("register.html")


#===============================================================
#                         For Login
#===============================================================

@app.route("/login", methods=["POST","GET"])

def login():
    if "user_id" in session:
        return redirect(url_for("user_dashboard"))
   
    if request.method=='POST':
        

        email = request.form["email"]
        password = request.form["password"]

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):
            session["user_id"] = user.id
            session["name"] = user.name
            session["role"] = user.role   

            if user.role == "admin":
                return redirect(url_for("admin_dashboard"))
            else:
                return redirect(url_for("user_dashboard"))
        else:
            flash("Invalid Credentials","error")
    
    return render_template("login.html")


#===============================================================
#                      For User_dashboard
#===============================================================

@app.route("/user_dashboard",methods=["GET","POST"])
@auth_required("user")
def user_dashboard():
    logs=Log.query.filter_by(user_id=g.user.id).order_by(Log.date.desc()).all()
    return render_template("dashboard.html",logs=logs)


#===============================================================
#                        For Add Task
#===============================================================

@app.route("/user_dashboard/add_task",methods=["GET","POST"])
@auth_required("user","admin")
def add_task():
    if request.method=="POST":
        date=request.form["date"]
        check_in=request.form["check_in"]
        check_out=request.form["check_out"]
        task=request.form["task"]     
        exsting_date=Log.query.filter_by(user_id=g.user.id,date=date).first()
        try:    
            if exsting_date:
                    flash("This Date's task already add","error")
                    return redirect(url_for("add_task"))
            t1 = datetime.strptime(check_in, "%H:%M")
            t2 = datetime.strptime(check_out, "%H:%M")

            total_second=int((t2 - t1).total_seconds())
            hours,reminder= divmod(total_second,3600)
            minutes,seconds=divmod(reminder,60)
            total_hours=f"{int(hours):02}:{int(minutes):02}:{int(seconds):02}"
            if t2 <= t1:
                flash("Check-out must be after check-in", "error")
                return redirect(url_for("add_task"))
            current_datetime=datetime.now()
            current_date=current_datetime.date()
            if date>str(current_date):
                flash("you can't add task for future date")
                return redirect(url_for("add_task"))
            add_task=Log(date=date,check_in=check_in,check_out=check_out,task=task,total_hours=total_hours,user_id=g.user.id)
            db.session.add(add_task)
            db.session.commit()
            flash("Task Created Successfully","success")
            if g.user.role=="admin":
                return redirect(url_for("admin_dashboard"))
            else:
                return redirect(url_for("user_dashboard"))
        except Exception as e:
            flash(str(e),"error")
            db.session.rollback()
            return redirect(url_for("user_dashboard"))
    return render_template("add_task.html")

#===============================================================
#                      For Admin_dashboard
#===============================================================

@app.route("/admin_dashboard",methods=["GET","POST"])
@auth_required("admin")
def admin_dashboard():
    logs=Log.query.filter_by(user_id=g.user.id).order_by(Log.date.desc()).all()
    return render_template("admin_dashboard.html",logs=logs)


#===============================================================
#                      For list of all_user
#===============================================================

@app.route("/admin_dashboard/all_user",methods=["GET","POST"])
@auth_required("admin")
def all_user():
    all_user=User.query.filter_by(role="user").all()
    return render_template("all_user.html",users=all_user)


#===============================================================
#             For View user's task from admin side
#===============================================================

@app.route("/admin_dashboard/all_user/<int:user_id>",methods=["GET",'POST'])
@auth_required("admin")
def view_usertask(user_id):
    check_user=User.query.filter_by(id=user_id).first()
    if not check_user:
        flash("This user_id is not avilable","error")
        return redirect(url_for("all_user"))
    user=User.query.filter_by(id=user_id).first()
    user_log=Log.query.filter_by(user_id=user_id).all()

    return render_template("admin_usertask.html",logs=user_log,user=user)

#===============================================================
#                        For Edit Task
#===============================================================

@app.route("/edit_task/<int:log_id>",methods=["GET","POST"])
@auth_required("user","admin")
def edit_task(log_id):
    if request.method=="GET":
        log=Log.query.filter_by(id=log_id).first()
        if not log:
            flash ("Log not found","error")
            if g.user.role=="admin":
                return redirect(url_for("admin_dashboard"))
            else:
                return redirect(url_for("user_dashboard"))
        if g.user.role=="user":
            if log.user_id!=g.user.id:
                flash ("log not found","error")
                return redirect(url_for('user_dashboard'))
        return render_template("edit_task.html",task=log,user=g.user)    
    if request.method=="POST":
        log=Log.query.filter_by(id=log_id).first()
        task=request.form['task']
        date=request.form['date']
        check_in=request.form["check_in"]
        check_out=request.form["check_out"]
        try:
            if str(log.date)!=date:
                exsting_date=Log.query.filter_by(user_id=g.user.id,date=date).first()
                print(date)
            
                if exsting_date:
                    flash("This Date's task already add","error")
                    return redirect(url_for("edit_task",log_id=log_id))
                current_datetime=datetime.now()
                current_date=current_datetime.date()
                if date>str(current_date):
                    flash("you can't add task for future date")
                    return redirect(url_for("edit_task",log_id=log_id))
            def parse_time(value):
                try:
                    return datetime.strptime(value, "%H:%M:%S")
                except ValueError:
                    return datetime.strptime(value, "%H:%M")
            t1 = parse_time(request.form["check_in"])
            t2 = parse_time(request.form["check_out"])
            total_second=int((t2 - t1).total_seconds())
            hours,reminder= divmod(total_second,3600)
            minutes,seconds=divmod(reminder,60)
            total_hours=f"{int(hours):02}:{int(minutes):02}:{int(seconds):02}"
            if t2 <= t1:
                flash("Check-out must be after check-in", "error")
                return redirect(url_for("edit_task",log_id=log_id))    
            log.task=task
            log.date=date
            log.check_in=check_in
            log.check_out=check_out
            log.total_hours = total_hours
            db.session.commit()
            flash("Task update successfully","success")
            if g.user.role=="admin":
                return redirect(url_for("admin_dashboard"))
            else:
                return redirect(url_for("user_dashboard"))
        except Exception as e:
            flash(str(e),"error")
            db.session.rollback()
            return redirect(url_for("edit_task",log_id=log_id))
        


#===============================================================
#                       For Delete Task
#===============================================================

@app.route("/delete_task/<int:log_id>",methods=["POST"])
@auth_required("user","admin")
def delete_task(log_id):
    log=Log.query.filter_by(id=log_id).first()
    if not log:
        flash ("Log not found","error")
        if g.user.role=="admin":
            return redirect(url_for("view_usertask",user_id=log.user_id))
        else:
            return redirect(url_for("user_dashboard"))
    db.session.delete(log)
    db.session.commit()
    admin=User.query.filter_by(id=log.user_id).first()
    if admin.role=="admin":
        flash("Log delete successfully","success")
        return redirect(url_for("admin_dashboard"))
    if g.user.role=="admin":
       flash("Log delete successfully","success")
       return redirect(url_for("view_usertask", user_id=log.user_id))
    else:
        flash("Log delete successfully","success")
        return redirect(url_for("user_dashboard"))


#===============================================================
#                         For Logout
#===============================================================

@app.route("/logout",methods=['POST','GET'])
@auth_required("user","admin")
def logout():
    session.clear()
    return redirect(url_for('home'))


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
    