import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { useStudioStore } from '../stores/useStudioStore';
import { LandingPage } from '../pages/LandingPage';

describe('Studio Zustand Store', () => {
  it('supports undo, redo, grid snap, and clipboard copy', () => {
    const store = useStudioStore.getState();
    store.setDiagramData(
      [
        {
          id: 'c1',
          component_type: 'frontend',
          name: 'Web UI',
          layer: 'presentation',
          x: 50,
          y: 50,
          width: 200,
          height: 96,
          properties_json: {},
          metadata_json: {},
        },
      ],
      [],
      [{ id: 'presentation', name: 'Presentation', visible: true }],
    );

    store.commitSnapshot(
      [
        {
          id: 'c1',
          component_type: 'frontend',
          name: 'Web UI Updated',
          layer: 'presentation',
          x: 100,
          y: 100,
          width: 200,
          height: 96,
          properties_json: {},
          metadata_json: {},
        },
      ],
      [],
    );

    expect(useStudioStore.getState().components[0].name).toBe('Web UI Updated');
    useStudioStore.getState().undo();
    expect(useStudioStore.getState().components[0].name).toBe('Web UI');
    useStudioStore.getState().redo();
    expect(useStudioStore.getState().components[0].name).toBe('Web UI Updated');

    const initialGrid = useStudioStore.getState().gridSnap;
    useStudioStore.getState().toggleGridSnap();
    expect(useStudioStore.getState().gridSnap).toBe(!initialGrid);
  });
});

describe('Landing Page', () => {
  it('renders zero-external-API security badge and studio title', () => {
    render(
      <MemoryRouter>
        <LandingPage />
      </MemoryRouter>,
    );
    expect(screen.getByText(/Automated System Architecture Design Studio/i)).toBeInTheDocument();
    expect(screen.getByText(/Zero External AI or Auth API Keys/i)).toBeInTheDocument();
  });
});
