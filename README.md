# Re-Entry Capsule Simulation
Physics Hackathon Project

## Overview
A real-time atmospheric re-entry simulator built in Python using Pygame.  
It models a space capsule descending from orbit to landing using realistic physics,
including gravity, atmospheric drag, lift,  hypersonic heating, ablation, and parachute deployment.

## Requirements
Python 3.10+

Install dependencies:
pip install pygame numpy scipy pandas

## How to Use

1. Run the simulation in the capsule directory:
   python main3.py
   
3. Click  2 points in space to set the starting position and initial velocity.

4. Controls:
   - Speed + / − to change simulation speed
   - View toggle to switch between capsule view and planet view
   - Zoom (in planet view) to change scale
   - Left / Right arrows : Adjust capsule angle and trajectory

The simulation runs in real time and models the full descent from high altitude to landing.

Tip: Starting closer to Earth increases the chances of surviving re-entry.
