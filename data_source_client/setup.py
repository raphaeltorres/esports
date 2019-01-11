import setuptools

with open("README.md", "r") as fh:
    long_description = fh.read()

dependencies = [
    'requests',
    'marshmallow==2.17.0',
]

setuptools.setup(
    name="data_source_client",
    version="0.0.1",
    author="",
    author_email="dev@augmatics.tech",
    description="An integration middleware for data source and esports",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://bitbucket.org/augmatics-ph/esports_backend/",
    packages=setuptools.find_packages(),
    install_requires=dependencies,
    classifiers=[
        "Programming Language :: Python :: 3",
        "Operating System :: OS Independent",
    ],
)
