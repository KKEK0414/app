import React, { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import axios from 'axios';
import { io } from 'socket.io-client';
import Editor from '@monaco-editor/react';
import { Button } from '../components/ui/button';
import { Card, CardContent } from '../components/ui/card';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import { ResizableHandle, ResizablePanel, ResizablePanelGroup } from 'react-resizable-panels';
import { ArrowLeft, Play, Save, Users, Sparkles, Terminal, FileInput, X } from 'lucide-react';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { LANGUAGE_OPTIONS, LANGUAGE_BOILERPLATES } from '../utils/languages';
import { toast } from 'sonner';
import { cn } from '../lib/utils';

const EditorPage = () => {
  const { projectId } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [project, setProject] = useState(null);
  const [code, setCode] = useState('');
  const [language, setLanguage] = useState('python');
  const [stdin, setStdin] = useState('');
  const [output, setOutput] = useState('');
  const [error, setError] = useState('');
  const [running, setRunning] = useState(false);
  const [saving, setSaving] = useState(false);
  const [aiMessages, setAiMessages] = useState([]);
  const [aiInput, setAiInput] = useState('');
  const [aiLoading, setAiLoading] = useState(false);
  const [showAiPanel, setShowAiPanel] = useState(true);
  const [collaborators, setCollaborators] = useState([]);
  const socketRef = useRef(null);
  const editorRef = useRef(null);

  const API_URL = process.env.REACT_APP_BACKEND_URL + '/api';
  const SOCKET_URL = process.env.REACT_APP_BACKEND_URL;

  useEffect(() => {
    fetchProject();
    initializeSocket();
    return () => {
      if (socketRef.current) {
        socketRef.current.disconnect();
      }
    };
  }, [projectId]);

  const initializeSocket = () => {
    socketRef.current = io(SOCKET_URL, {
      transports: ['websocket', 'polling']
    });

    socketRef.current.on('connect', () => {
      console.log('Socket connected');
      socketRef.current.emit('join_room', {
        room_id: projectId,
        username: user?.username || 'Guest'
      });
    });

    socketRef.current.on('user_joined', (data) => {
      setCollaborators(data.users);
      if (data.code && !code) {
        setCode(data.code);
      }
      toast.success(`${data.username} joined`);
    });

    socketRef.current.on('user_left', (data) => {
      toast.info(`${data.username} left`);
    });

    socketRef.current.on('code_update', (data) => {
      setCode(data.code);
    });

    socketRef.current.on('language_update', (data) => {
      setLanguage(data.language);
      toast.info(`Language changed to ${data.language}`);
    });
  };

  const fetchProject = async () => {
    try {
      const response = await axios.get(`${API_URL}/projects/${projectId}`);
      setProject(response.data);
      setCode(response.data.code);
      setLanguage(response.data.language);
      setStdin(response.data.stdin || '');
    } catch (error) {
      console.error('Failed to fetch project:', error);
      toast.error('Failed to load project');
      navigate('/dashboard');
    }
  };

  const handleCodeChange = (value) => {
    setCode(value || '');
    if (socketRef.current) {
      socketRef.current.emit('code_change', {
        room_id: projectId,
        code: value || ''
      });
    }
  };

  const handleLanguageChange = (newLanguage) => {
    setLanguage(newLanguage);
    setCode(LANGUAGE_BOILERPLATES[newLanguage] || '');
    if (socketRef.current) {
      socketRef.current.emit('language_change', {
        room_id: projectId,
        language: newLanguage
      });
    }
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await axios.put(`${API_URL}/projects/${projectId}`, {
        code,
        language,
        stdin
      });
      toast.success('Project saved!');
    } catch (error) {
      toast.error('Failed to save project');
    } finally {
      setSaving(false);
    }
  };

  const handleRun = async () => {
    setRunning(true);
    setOutput('');
    setError('');
    try {
      const submitResponse = await axios.post(`${API_URL}/execute`, {
        source_code: code,
        language,
        stdin
      });
      
      const token = submitResponse.data.token;
      const resultResponse = await axios.get(`${API_URL}/execute/${token}`);
      
      if (resultResponse.data.stdout) {
        setOutput(resultResponse.data.stdout);
      }
      if (resultResponse.data.stderr) {
        setError(resultResponse.data.stderr);
      }
      if (resultResponse.data.compile_output) {
        setError(resultResponse.data.compile_output);
      }
      
      const status = resultResponse.data.status.description;
      if (status === 'Accepted') {
        toast.success('Code executed successfully!');
      } else {
        toast.error(`Execution failed: ${status}`);
      }
    } catch (error) {
      toast.error('Execution failed');
      setError(error.response?.data?.detail || 'Execution error');
    } finally {
      setRunning(false);
    }
  };

  const handleAiAssist = async () => {
    if (!aiInput.trim()) return;
    
    const userMessage = { role: 'user', content: aiInput };
    setAiMessages(prev => [...prev, userMessage]);
    setAiInput('');
    setAiLoading(true);

    try {
      const response = await axios.post(`${API_URL}/ai/assist`, {
        message: aiInput,
        code_context: code,
        language
      });
      
      const aiMessage = { role: 'assistant', content: response.data.response };
      setAiMessages(prev => [...prev, aiMessage]);
    } catch (error) {
      toast.error('AI assistant failed');
    } finally {
      setAiLoading(false);
    }
  };

  const handleEditorDidMount = (editor) => {
    editorRef.current = editor;
  };

  if (!project) {
    return (
      <div className="min-h-screen bg-[#09090b] flex items-center justify-center">
        <p className="text-muted-foreground">Loading editor...</p>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col bg-[#09090b]" data-testid="editor-page">
      <nav className="glass border-b border-white/10 px-6 py-3 flex items-center justify-between z-50">
        <div className="flex items-center gap-4">
          <Button variant="ghost" size="sm" onClick={() => navigate('/dashboard')} data-testid="back-to-dashboard-btn">
            <ArrowLeft className="w-4 h-4 mr-2" />
            Back
          </Button>
          <h1 className="text-lg font-semibold" style={{ fontFamily: 'Outfit, sans-serif' }}>{project.name}</h1>
        </div>

        <div className="flex items-center gap-3">
          <Select value={language} onValueChange={handleLanguageChange}>
            <SelectTrigger className="w-[140px]" data-testid="language-selector">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {LANGUAGE_OPTIONS.map(lang => (
                <SelectItem key={lang.value} value={lang.value}>{lang.label}</SelectItem>
              ))}
            </SelectContent>
          </Select>

          <Button onClick={handleRun} disabled={running} className="glow-effect" data-testid="run-code-btn">
            <Play className="w-4 h-4 mr-2" />
            {running ? 'Running...' : 'Run'}
          </Button>

          <Button onClick={handleSave} disabled={saving} variant="outline" data-testid="save-project-btn">
            <Save className="w-4 h-4 mr-2" />
            {saving ? 'Saving...' : 'Save'}
          </Button>

          <div className="flex items-center gap-2 px-3 py-2 rounded-md bg-secondary" data-testid="collaborators-count">
            <Users className="w-4 h-4" />
            <span className="text-sm">{collaborators.length}</span>
          </div>
        </div>
      </nav>

      <ResizablePanelGroup direction="horizontal" className="flex-1">
        <ResizablePanel defaultSize={showAiPanel ? 70 : 100} minSize={30}>
          <ResizablePanelGroup direction="vertical">
            <ResizablePanel defaultSize={65} minSize={30}>
              <div className="h-full border-r border-white/10">
                <Editor
                  height="100%"
                  defaultLanguage={language}
                  language={language}
                  value={code}
                  onChange={handleCodeChange}
                  onMount={handleEditorDidMount}
                  theme="vs-dark"
                  options={{
                    fontSize: 14,
                    minimap: { enabled: false },
                    lineNumbers: 'on',
                    scrollBeyondLastLine: false,
                    automaticLayout: true,
                    tabSize: 2,
                    fontFamily: 'JetBrains Mono, monospace'
                  }}
                />
              </div>
            </ResizablePanel>

            <ResizableHandle />

            <ResizablePanel defaultSize={35} minSize={20}>
              <div className="h-full flex border-r border-white/10">
                <div className="flex-1 flex flex-col border-r border-white/10">
                  <div className="px-4 py-2 border-b border-white/10 flex items-center gap-2">
                    <FileInput className="w-4 h-4" />
                    <span className="text-sm font-medium">Input</span>
                  </div>
                  <div className="flex-1 p-4">
                    <textarea
                      value={stdin}
                      onChange={(e) => setStdin(e.target.value)}
                      placeholder="Enter input for your program..."
                      className="w-full h-full bg-transparent border border-white/10 rounded-md p-3 text-sm font-mono resize-none focus:outline-none focus:ring-2 focus:ring-primary"
                      data-testid="stdin-input"
                    />
                  </div>
                </div>

                <div className="flex-1 flex flex-col">
                  <div className="px-4 py-2 border-b border-white/10 flex items-center gap-2">
                    <Terminal className="w-4 h-4" />
                    <span className="text-sm font-medium">Output</span>
                  </div>
                  <div className="flex-1 p-4 overflow-auto" data-testid="output-console">
                    {output && (
                      <pre className="text-sm font-mono text-green-400 whitespace-pre-wrap">{output}</pre>
                    )}
                    {error && (
                      <pre className="text-sm font-mono text-red-400 whitespace-pre-wrap">{error}</pre>
                    )}
                    {!output && !error && (
                      <p className="text-sm text-muted-foreground">Output will appear here...</p>
                    )}
                  </div>
                </div>
              </div>
            </ResizablePanel>
          </ResizablePanelGroup>
        </ResizablePanel>

        {showAiPanel && (
          <>
            <ResizableHandle />
            <ResizablePanel defaultSize={30} minSize={20} maxSize={50}>
              <div className="h-full flex flex-col bg-card/50" data-testid="ai-assistant-panel">
                <div className="px-4 py-3 border-b border-white/10 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Sparkles className="w-5 h-5 text-primary" />
                    <span className="font-semibold">AI Assistant</span>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => setShowAiPanel(false)}
                    data-testid="close-ai-panel-btn"
                  >
                    <X className="w-4 h-4" />
                  </Button>
                </div>

                <div className="flex-1 overflow-auto p-4 space-y-4">
                  {aiMessages.length === 0 ? (
                    <div className="text-center py-8">
                      <Sparkles className="w-12 h-12 mx-auto mb-3 text-primary/50" />
                      <p className="text-sm text-muted-foreground">Ask me anything about your code!</p>
                    </div>
                  ) : (
                    aiMessages.map((msg, idx) => (
                      <div
                        key={idx}
                        className={cn(
                          'p-3 rounded-lg',
                          msg.role === 'user'
                            ? 'bg-primary/20 ml-8'
                            : 'bg-secondary mr-8'
                        )}
                        data-testid={`ai-message-${idx}`}
                      >
                        <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                      </div>
                    ))
                  )}
                  {aiLoading && (
                    <div className="p-3 rounded-lg bg-secondary mr-8">
                      <p className="text-sm text-muted-foreground">Thinking...</p>
                    </div>
                  )}
                </div>

                <div className="p-4 border-t border-white/10">
                  <div className="flex gap-2">
                    <Input
                      value={aiInput}
                      onChange={(e) => setAiInput(e.target.value)}
                      onKeyPress={(e) => e.key === 'Enter' && !e.shiftKey && handleAiAssist()}
                      placeholder="Ask AI assistant..."
                      disabled={aiLoading}
                      data-testid="ai-input"
                    />
                    <Button onClick={handleAiAssist} disabled={aiLoading || !aiInput.trim()} data-testid="ai-send-btn">
                      <Sparkles className="w-4 h-4" />
                    </Button>
                  </div>
                </div>
              </div>
            </ResizablePanel>
          </>
        )}
      </ResizablePanelGroup>

      {!showAiPanel && (
        <Button
          className="fixed bottom-6 right-6 glow-effect"
          onClick={() => setShowAiPanel(true)}
          data-testid="open-ai-panel-btn"
        >
          <Sparkles className="w-4 h-4 mr-2" />
          AI Assistant
        </Button>
      )}
    </div>
  );
};

export default EditorPage;