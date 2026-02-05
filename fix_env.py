#!/usr/bin/env python3
"""Create a clean .env file without encoding issues"""

# Delete existing .env file if it exists
import os
if os.path.exists('.env'):
    os.remove('.env')
    print("Removed existing .env file")

# Create new .env file with proper UTF-8 encoding
with open('.env', 'w', encoding='utf-8') as f:
    f.write('DATABASE_URL=sqlite:///./interview_prep.db\n')
    f.write('OPENAI_API_KEY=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\n')
    f.write('SECRET_KEY=your-secret-key-here\n')

print("✅ Clean .env file created successfully!")
print("File contents:")
with open('.env', 'r', encoding='utf-8') as f:
    print(f.read())