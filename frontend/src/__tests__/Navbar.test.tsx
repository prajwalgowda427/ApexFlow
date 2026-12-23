import React from 'react'
import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { BrowserRouter } from 'react-router-dom'
import { Navbar } from '@/components/Navbar'

const TestWrapper = ({ children }: { children: React.ReactNode }) => (
  <BrowserRouter>{children}</BrowserRouter>
)

describe('Navbar', () => {
  it('renders ApexFlow logo and name', () => {
    render(
      <TestWrapper>
        <Navbar />
      </TestWrapper>
    )
    expect(screen.getByText(/ApexFlow/i)).toBeInTheDocument()
  })

  it('renders navigation links', () => {
    render(
      <TestWrapper>
        <Navbar />
      </TestWrapper>
    )
    expect(screen.getByText(/Product/i)).toBeInTheDocument()
    expect(screen.getByText(/Features/i)).toBeInTheDocument()
  })
})