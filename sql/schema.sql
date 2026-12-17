
CREATE TABLE loan_products (
	id SERIAL NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	annual_rate FLOAT NOT NULL, 
	max_amount FLOAT NOT NULL, 
	max_months INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
)

;

CREATE TABLE roles (
	id SERIAL NOT NULL, 
	name VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
)

;

CREATE TABLE users (
	id SERIAL NOT NULL, 
	email VARCHAR(254) NOT NULL, 
	password_hash TEXT NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	role_id INTEGER NOT NULL, 
	active BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(role_id) REFERENCES roles (id)
)

;
CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE TABLE customer_profiles (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	phone VARCHAR(40) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
)

;

CREATE TABLE applications (
	id SERIAL NOT NULL, 
	customer_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	amount FLOAT NOT NULL, 
	months INTEGER NOT NULL, 
	annual_rate FLOAT NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	features JSON NOT NULL, 
	created TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (amount>0), 
	CHECK (months>0), 
	CHECK (annual_rate>=0), 
	FOREIGN KEY(customer_id) REFERENCES customer_profiles (id), 
	FOREIGN KEY(product_id) REFERENCES loan_products (id)
)

;
CREATE INDEX ix_applications_status ON applications (status);
CREATE INDEX ix_applications_customer_id ON applications (customer_id);

CREATE TABLE audit_events (
	id SERIAL NOT NULL, 
	application_id INTEGER, 
	user_id INTEGER NOT NULL, 
	action VARCHAR(80) NOT NULL, 
	previous VARCHAR(40) NOT NULL, 
	"new" VARCHAR(40) NOT NULL, 
	details TEXT NOT NULL, 
	created TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(application_id) REFERENCES applications (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
)

;
CREATE INDEX ix_audit_events_application_id ON audit_events (application_id);

CREATE TABLE bureau_reports (
	id SERIAL NOT NULL, 
	application_id INTEGER NOT NULL, 
	external_id VARCHAR(100) NOT NULL, 
	report JSON NOT NULL, 
	retrieved TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (application_id), 
	FOREIGN KEY(application_id) REFERENCES applications (id), 
	UNIQUE (external_id)
)

;

CREATE TABLE debt_obligations (
	id SERIAL NOT NULL, 
	application_id INTEGER NOT NULL, 
	monthly_payment FLOAT NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (monthly_payment>=0), 
	UNIQUE (application_id), 
	FOREIGN KEY(application_id) REFERENCES applications (id)
)

;

CREATE TABLE decisions (
	id SERIAL NOT NULL, 
	application_id INTEGER NOT NULL, 
	officer_id INTEGER NOT NULL, 
	approved BOOLEAN NOT NULL, 
	reason TEXT NOT NULL, 
	created TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (application_id), 
	FOREIGN KEY(application_id) REFERENCES applications (id), 
	FOREIGN KEY(officer_id) REFERENCES users (id)
)

;

CREATE TABLE documents (
	id SERIAL NOT NULL, 
	application_id INTEGER NOT NULL, 
	filename VARCHAR(200) NOT NULL, 
	mime VARCHAR(80) NOT NULL, 
	sha256 VARCHAR(64) NOT NULL, 
	size INTEGER NOT NULL, 
	verified BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(application_id) REFERENCES applications (id)
)

;
CREATE INDEX ix_documents_application_id ON documents (application_id);

CREATE TABLE income_records (
	id SERIAL NOT NULL, 
	application_id INTEGER NOT NULL, 
	monthly FLOAT NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (monthly>0), 
	UNIQUE (application_id), 
	FOREIGN KEY(application_id) REFERENCES applications (id)
)

;

CREATE TABLE notifications (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	application_id INTEGER NOT NULL, 
	text TEXT NOT NULL, 
	read BOOLEAN NOT NULL, 
	created TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(application_id) REFERENCES applications (id)
)

;
CREATE INDEX ix_notifications_user_id ON notifications (user_id);

CREATE TABLE review_tasks (
	id SERIAL NOT NULL, 
	application_id INTEGER NOT NULL, 
	reviewer_id INTEGER NOT NULL, 
	conclusion TEXT NOT NULL, 
	result VARCHAR(40) NOT NULL, 
	created TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(application_id) REFERENCES applications (id), 
	FOREIGN KEY(reviewer_id) REFERENCES users (id)
)

;
CREATE INDEX ix_review_tasks_application_id ON review_tasks (application_id);

CREATE TABLE scoring_results (
	id SERIAL NOT NULL, 
	application_id INTEGER NOT NULL, 
	probability FLOAT NOT NULL, 
	category VARCHAR(30) NOT NULL, 
	score INTEGER NOT NULL, 
	model_version VARCHAR(100) NOT NULL, 
	factors JSON NOT NULL, 
	route VARCHAR(100) NOT NULL, 
	created TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (probability>=0 AND probability<=1), 
	FOREIGN KEY(application_id) REFERENCES applications (id)
)

;
CREATE INDEX ix_scoring_results_application_id ON scoring_results (application_id);
